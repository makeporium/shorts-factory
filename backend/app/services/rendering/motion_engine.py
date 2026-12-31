"""Procedural 3D & motion-graphics explainer renderer (1080x1920 @ 30fps).
Pure numpy + OpenCV + Pillow piped directly into FFmpeg — zero external 3D apps required.
"""
import math
import subprocess
from pathlib import Path
from typing import Callable, Tuple
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from app.core.tools import find_ffmpeg

WIDTH, HEIGHT, FPS = 1080, 1920, 30


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def make_studio_backdrop(accent_bgr: Tuple[int, int, int] = (40, 165, 255)) -> np.ndarray:
    """Clean dark engineering-studio gradient backdrop with subtle blueprint grid."""
    y = np.linspace(0, 1, HEIGHT, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, WIDTH, dtype=np.float32)[None, :]
    cx, cy = 0.5, 0.44
    dist = np.sqrt((x - cx) ** 2 + ((y - cy) * 1.45) ** 2)
    glow = np.clip(1.0 - dist * 1.45, 0.0, 1.0) ** 2.1

    bg = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
    bg[:, :, 0] = 18 + glow * 26  # B
    bg[:, :, 1] = 16 + glow * 20  # G
    bg[:, :, 2] = 15 + glow * 16  # R
    bg = np.clip(bg, 0, 255).astype(np.uint8)

    # Subtle engineering grid
    for gx in range(60, WIDTH, 90):
        cv2.line(bg, (gx, 0), (gx, HEIGHT), (28, 31, 38), 1)
    for gy in range(80, HEIGHT, 90):
        cv2.line(bg, (0, gy), (WIDTH, gy), (28, 31, 38), 1)
    return bg


def project_3d(
    pts: np.ndarray,
    rot_x: float,
    rot_y: float,
    cam_dist: float = 6.5,
    scale: float = 1350.0,
    offset_y: float = -60.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Rotate 3D points and perspective-project onto 1080x1920 screen."""
    cx, sx = math.cos(rot_x), math.sin(rot_x)
    cy, sy = math.cos(rot_y), math.sin(rot_y)

    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float32)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float32)
    rotated = pts @ ry.T @ rx.T

    z = rotated[:, 2] + cam_dist
    z = np.clip(z, 0.5, 50.0)
    px = (rotated[:, 0] / z) * scale + WIDTH * 0.5
    py = (-rotated[:, 1] / z) * scale + HEIGHT * 0.44 + offset_y
    return np.stack([px, py], axis=1), rotated


def draw_shaded_cylinder(
    frame: np.ndarray,
    radius: float,
    y0: float,
    y1: float,
    base_rgb: Tuple[int, int, int],
    rot_x: float,
    rot_y: float,
    segments: int = 32,
    light_dir: np.ndarray | None = None,
    threads: int = 0,
    thread_depth: float = 0.0,
    rings: int = 2,
) -> None:
    """Draw a depth-sorted, directionally shaded 3D cylinder (with optional helical screw threads!)."""
    if light_dir is None:
        light_dir = np.array([0.45, 0.55, 0.70], dtype=np.float32)
        light_dir /= np.linalg.norm(light_dir)

    thetas = np.linspace(0, 2 * math.pi, segments + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, rings + 1, dtype=np.float32)

    quads = []
    for j in range(rings):
        ya, yb = ys[j], ys[j + 1]
        for i in range(segments):
            t0, t1 = thetas[i], thetas[i + 1]
            ra0 = radius + (thread_depth * math.sin(threads * (ya - y0) / max(0.01, y1 - y0) * 2 * math.pi + t0) if threads else 0.0)
            ra1 = radius + (thread_depth * math.sin(threads * (ya - y0) / max(0.01, y1 - y0) * 2 * math.pi + t1) if threads else 0.0)
            rb0 = radius + (thread_depth * math.sin(threads * (yb - y0) / max(0.01, y1 - y0) * 2 * math.pi + t0) if threads else 0.0)
            rb1 = radius + (thread_depth * math.sin(threads * (yb - y0) / max(0.01, y1 - y0) * 2 * math.pi + t1) if threads else 0.0)

            pts = np.array([
                [ra0 * math.cos(t0), ya, ra0 * math.sin(t0)],
                [ra1 * math.cos(t1), ya, ra1 * math.sin(t1)],
                [rb1 * math.cos(t1), yb, rb1 * math.sin(t1)],
                [rb0 * math.cos(t0), yb, rb0 * math.sin(t0)],
            ], dtype=np.float32)
            scr, rot = project_3d(pts, rot_x, rot_y)

            v1 = rot[1] - rot[0]
            v2 = rot[3] - rot[0]
            normal = np.cross(v1, v2)
            n_len = float(np.linalg.norm(normal))
            if n_len < 1e-6:
                continue
            normal /= n_len
            depth = float(rot[:, 2].mean())

            # Metallic Phong-like shading
            ndotl = max(0.0, abs(float(np.dot(normal, light_dir))))
            spec = max(0.0, abs(float(np.dot(normal, light_dir + np.array([0, 0, 1], dtype=np.float32))))) ** 10
            shade = 0.28 + 0.72 * ndotl
            r = int(np.clip(base_rgb[0] * shade + spec * 18, 0, 255))
            g = int(np.clip(base_rgb[1] * shade + spec * 18, 0, 255))
            b = int(np.clip(base_rgb[2] * shade + spec * 20, 0, 255))
            quads.append((depth, scr.astype(np.int32), (b, g, r)))

    quads.sort(key=lambda q: q[0], reverse=True)
    for _, poly, bgr in quads:
        cv2.fillConvexPoly(frame, poly, bgr, lineType=cv2.LINE_AA)


def draw_shaded_hex_head(
    frame: np.ndarray,
    radius: float,
    y0: float,
    y1: float,
    base_rgb: Tuple[int, int, int],
    rot_x: float,
    rot_y: float,
) -> None:
    """Draw a sharp, metallic 3D hexagonal bolt head."""
    light_dir = np.array([0.45, 0.60, 0.65], dtype=np.float32)
    light_dir /= np.linalg.norm(light_dir)
    angles = np.linspace(0, 2 * math.pi, 7, dtype=np.float32)
    faces = []
    # 6 side faces
    for i in range(6):
        a0, a1 = angles[i], angles[i + 1]
        pts = np.array([
            [radius * math.cos(a0), y0, radius * math.sin(a0)],
            [radius * math.cos(a1), y0, radius * math.sin(a1)],
            [radius * math.cos(a1), y1, radius * math.sin(a1)],
            [radius * math.cos(a0), y1, radius * math.sin(a0)],
        ], dtype=np.float32)
        scr, rot = project_3d(pts, rot_x, rot_y)
        n = np.cross(rot[1] - rot[0], rot[3] - rot[0])
        nl = float(np.linalg.norm(n)) or 1.0
        n /= nl
        ndotl = max(0.0, abs(float(np.dot(n, light_dir))))
        shade = 0.25 + 0.78 * ndotl
        col = tuple(int(np.clip(c * shade, 0, 255)) for c in (base_rgb[2], base_rgb[1], base_rgb[0]))
        faces.append((float(rot[:, 2].mean()), scr.astype(np.int32), col))

    # Top cap
    top_pts = np.array([[radius * math.cos(a), y1, radius * math.sin(a)] for a in angles[:-1]], dtype=np.float32)
    scr_top, rot_top = project_3d(top_pts, rot_x, rot_y)
    top_col = tuple(int(np.clip(c * 0.96, 0, 255)) for c in (base_rgb[2], base_rgb[1], base_rgb[0]))
    faces.append((float(rot_top[:, 2].mean()), scr_top.astype(np.int32), top_col))

    faces.sort(key=lambda f: f[0], reverse=True)
    for _, poly, bgr in faces:
        cv2.fillConvexPoly(frame, poly, bgr, lineType=cv2.LINE_AA)
        cv2.polylines(frame, [poly], True, (40, 44, 52), 2, lineType=cv2.LINE_AA)


_HUD_CACHE: dict[tuple, Tuple[np.ndarray, np.ndarray]] = {}


def draw_hud_overlay(
    frame_bgr: np.ndarray,
    badge: str,
    title: str,
    accent_rgb: Tuple[int, int, int] = (250, 204, 21),
    label_text: str | None = None,
) -> np.ndarray:
    """Fast cached anti-aliased editorial header & callout overlay (no full-frame PIL roundtrip!)."""
    key = (badge, title, accent_rgb, label_text)
    if key not in _HUD_CACHE:
        layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        f_badge = _load_font(28, bold=True)
        f_title = _load_font(54, bold=True)
        f_label = _load_font(34, bold=True)

        draw.rounded_rectangle([72, 110, 86, 152], radius=4, fill=(*accent_rgb, 255))
        draw.text((104, 110), badge.upper(), font=f_badge, fill=(210, 216, 228, 255))
        draw.text((72, 168), title, font=f_title, fill=(252, 252, 254, 255))

        if label_text:
            tw = draw.textlength(label_text, font=f_label)
            bx0 = int((WIDTH - tw) / 2 - 28)
            bx1 = int((WIDTH + tw) / 2 + 28)
            draw.rounded_rectangle([bx0, 1210, bx1, 1280], radius=14, fill=(18, 22, 30, 240), outline=(*accent_rgb, 255), width=3)
            draw.text((bx0 + 28, 1222), label_text, font=f_label, fill=(*accent_rgb, 255))

        arr = np.array(layer)
        bgr = arr[:, :, [2, 1, 0]].astype(np.float32)
        alpha = (arr[:, :, 3:4].astype(np.float32)) / 255.0
        _HUD_CACHE[key] = (bgr, alpha)

    bgr, alpha = _HUD_CACHE[key]
    mask = alpha[:, :, 0] > 0.01
    # Only blend the non-transparent pixels (super fast!)
    out = frame_bgr
    out[mask] = (out[mask].astype(np.float32) * (1.0 - alpha[mask]) + bgr[mask] * alpha[mask]).astype(np.uint8)
    return out


def pipe_frames_to_mp4(
    frame_fn: Callable[[int, int], np.ndarray],
    duration_sec: float,
    output_mp4: Path,
    audio_path: Path,
    captions_ass_path: Path | None = None,
    music_path: Path | None = None,
) -> None:
    """Stream raw BGR frames straight into FFmpeg H.264/AAC (zero temp image bloat!)."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not found.")

    total_frames = max(30, int(round(duration_sec * FPS)))
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        ffmpeg, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24",
        "-s", f"{WIDTH}x{HEIGHT}",
        "-r", str(FPS),
        "-i", "-",
        "-i", str(audio_path),
    ]
    filter_parts = []
    if music_path and music_path.exists():
        cmd.extend(["-stream_loop", "-1", "-i", str(music_path)])
        filter_parts.append("[1:a]volume=1.0[narr];[2:a]volume=0.20[bgm];[narr][bgm]amix=inputs=2:duration=first[aout]")
        amap = "[aout]"
    else:
        amap = "1:a"

    if captions_ass_path and captions_ass_path.exists():
        ass_esc = captions_ass_path.resolve().as_posix().replace(":", "\\:").replace("'", "\\'")
        filter_parts.append(f"[0:v]ass='{ass_esc}'[vout]")
        vmap = "[vout]"
    else:
        vmap = "0:v"

    if filter_parts:
        cmd.extend(["-filter_complex", ";".join(filter_parts)])

    cmd.extend([
        "-map", vmap,
        "-map", amap,
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-shortest",
        "-movflags", "+faststart",
        str(output_mp4),
    ])

    err_log = output_mp4.with_suffix(".ffmpeg.log")
    with open(err_log, "wb") as log_f:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log_f)
        assert proc.stdin is not None
        try:
            for idx in range(total_frames):
                frame = frame_fn(idx, total_frames)
                proc.stdin.write(frame.tobytes())
                if idx % 150 == 0 or idx == total_frames - 1:
                    print(f"  frame {idx + 1}/{total_frames}", flush=True)
            proc.stdin.close()
            ret = proc.wait()
            if ret != 0:
                stderr = err_log.read_text(encoding="utf-8", errors="ignore")
                raise RuntimeError(f"FFmpeg encode failed: {stderr[-700:]}")
        except Exception:
            proc.kill()
            raise
    err_log.unlink(missing_ok=True)
