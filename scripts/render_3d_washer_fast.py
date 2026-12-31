"""Vectorized 3D metallic cylinder & hex bolt Short renderer (~15-25s for 938 frames @ 1080x1920 30fps)."""
import math
import subprocess
import sys
import time
import uuid
from pathlib import Path
import numpy as np
import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import AUDIO_DIR, RENDERS_DIR, TEMP_DIR, ensure_directories
from app.core.tools import find_ffmpeg
from app.services.voice.tts import probe_media_duration, probe_video_specs
from app.services.rendering.motion_engine import (
    WIDTH,
    HEIGHT,
    FPS,
    make_studio_backdrop,
    draw_hud_overlay,
    ease_out_cubic,
    ease_in_out,
    pipe_frames_to_mp4,
)

LIGHT = np.array([0.45, 0.55, 0.70], dtype=np.float32)
LIGHT /= np.linalg.norm(LIGHT)


def proj_batch(pts: np.ndarray, rot_x: float, rot_y: float, cam_dist: float = 6.2, scale: float = 1400.0):
    """Vectorized 3D->2D projection for shape (..., 3)."""
    cx, sx = math.cos(rot_x), math.sin(rot_x)
    cy, sy = math.cos(rot_y), math.sin(rot_y)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float32)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float32)
    m = (rx @ ry).T
    rot = pts @ m
    z = np.clip(rot[..., 2] + cam_dist, 0.5, 50.0)
    px = (rot[..., 0] / z) * scale + WIDTH * 0.5
    py = (-rot[..., 1] / z) * scale + HEIGHT * 0.42
    return np.stack([px, py], axis=-1), rot


def draw_cyl_fast(
    frame: np.ndarray,
    radius: float,
    y0: float,
    y1: float,
    base_rgb: tuple,
    rot_x: float,
    rot_y: float,
    segments: int = 24,
    rings: int = 1,
    threads: int = 0,
    thread_depth: float = 0.0,
):
    thetas = np.linspace(0, 2 * math.pi, segments + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, rings + 1, dtype=np.float32)
    TT, YY = np.meshgrid(thetas, ys)
    if threads:
        RR = radius + thread_depth * np.sin(threads * (YY - y0) / max(0.01, y1 - y0) * 2 * math.pi + TT)
    else:
        RR = np.full_like(TT, radius)
    X = RR * np.cos(TT)
    Z = RR * np.sin(TT)
    pts = np.stack([X, YY, Z], axis=-1)
    scr, rot = proj_batch(pts, rot_x, rot_y)

    # Vectorized quads (rings, segments, 4, 2)
    p0 = rot[:-1, :-1]
    p1 = rot[:-1, 1:]
    p2 = rot[1:, 1:]
    p3 = rot[1:, :-1]
    s0 = scr[:-1, :-1]
    s1 = scr[:-1, 1:]
    s2 = scr[1:, 1:]
    s3 = scr[1:, :-1]

    normals = np.cross(p1 - p0, p3 - p0)
    nlen = np.linalg.norm(normals, axis=-1, keepdims=True)
    normals = normals / np.clip(nlen, 1e-6, None)
    ndotl = np.abs(np.tensordot(normals, LIGHT, axes=([-1], [0])))
    shade = (0.28 + 0.72 * ndotl).reshape(-1)
    depths = ((p0[..., 2] + p1[..., 2] + p2[..., 2] + p3[..., 2]) * 0.25).reshape(-1)
    polys = np.stack([s0, s1, s2, s3], axis=-2).reshape(-1, 4, 2).astype(np.int32)

    order = np.argsort(depths)[::-1]
    b0, g0, r0 = base_rgb[2], base_rgb[1], base_rgb[0]
    for k in order:
        sh = float(shade[k])
        col = (int(min(255, b0 * sh)), int(min(255, g0 * sh)), int(min(255, r0 * sh)))
        cv2.fillConvexPoly(frame, polys[k], col, lineType=cv2.LINE_AA)


def draw_hex_fast(frame: np.ndarray, radius: float, y0: float, y1: float, base_rgb: tuple, rot_x: float, rot_y: float):
    angles = np.linspace(0, 2 * math.pi, 7, dtype=np.float32)[:-1]
    bot = np.stack([radius * np.cos(angles), np.full(6, y0), radius * np.sin(angles)], axis=-1).astype(np.float32)
    top = np.stack([radius * np.cos(angles), np.full(6, y1), radius * np.sin(angles)], axis=-1).astype(np.float32)
    sb, rb = proj_batch(bot, rot_x, rot_y)
    st, rt = proj_batch(top, rot_x, rot_y)

    faces = []
    b0, g0, r0 = base_rgb[2], base_rgb[1], base_rgb[0]
    for i in range(6):
        j = (i + 1) % 6
        poly = np.array([sb[i], sb[j], st[j], st[i]], dtype=np.int32)
        n = np.cross(rb[j] - rb[i], rt[i] - rb[i])
        n /= (float(np.linalg.norm(n)) or 1.0)
        ndotl = abs(float(np.dot(n, LIGHT)))
        sh = 0.25 + 0.78 * ndotl
        depth = float((rb[i, 2] + rb[j, 2] + rt[i, 2] + rt[j, 2]) * 0.25)
        faces.append((depth, poly, (int(min(255, b0 * sh)), int(min(255, g0 * sh)), int(min(255, r0 * sh)))))

    faces.append((float(rt[:, 2].mean()), st.astype(np.int32), (int(b0 * 0.96), int(g0 * 0.96), int(r0 * 0.96))))
    faces.sort(key=lambda x: x[0], reverse=True)
    for _, poly, col in faces:
        cv2.fillConvexPoly(frame, poly, col, lineType=cv2.LINE_AA)
        cv2.polylines(frame, [poly], True, (35, 38, 46), 2, lineType=cv2.LINE_AA)


def main():
    t_start = time.time()
    ensure_directories()
    ffmpeg = find_ffmpeg()

    voice_wav = AUDIO_DIR / "washer_brian_d9fa2.wav"
    ass_path = AUDIO_DIR / "washer_d9fa2_captions.ass"
    dur = probe_media_duration(voice_wav) or 31.27

    tmp = TEMP_DIR / f"mech_fast_{uuid.uuid4().hex[:4]}"
    tmp.mkdir(parents=True, exist_ok=True)
    bed = tmp / "bed.wav"
    expr = (
        "0.025*sin(2*PI*98*t)*(0.6+0.4*sin(2*PI*0.75*t))"
        "+0.018*sin(2*PI*146.83*t)"
        "+0.012*sin(2*PI*196*t)*(0.65+0.35*sin(2*PI*1.5*t))"
    )
    fade_out = max(0.5, dur - 1.5)
    subprocess.run(
        [ffmpeg, "-y", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={dur + 1:.2f}",
         "-af", f"lowpass=f=380,afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out:.2f}:d=1.5",
         "-ac", "2", str(bed)],
        check=True, capture_output=True,
    )

    base_bg = make_studio_backdrop()
    ring_angles = np.linspace(0, 2 * math.pi, 48, dtype=np.float32)

    def render_frame(idx: int, total: int) -> np.ndarray:
        t = idx / max(1, total - 1)
        frame = base_bg.copy()
        rot_x = 0.42 + 0.08 * math.sin(t * 2 * math.pi)
        rot_y = t * 3.8 * math.pi

        washer_y = -0.22
        if t < 0.22:
            p = ease_out_cubic(t / 0.22)
            bolt_y = 0.85 - 0.55 * p
            plate, washer, stress = False, False, "none"
            badge, title, accent, label = "ENGINEERING EXPLAINED", "Why Bolts Need Washers", (56, 189, 248), None
        elif t < 0.50:
            p = ease_in_out((t - 0.22) / 0.28)
            bolt_y = 0.30 - 0.42 * min(1.0, p * 1.4)
            plate, washer, stress = True, False, "high"
            pct = (int(40 + 60 * min(1.0, p * 1.5)) // 5) * 5
            badge, title, accent, label = "WITHOUT A WASHER", "Force Concentrates", (248, 113, 113), f"PEAK STRESS: {pct}% (DAMAGE RISK)"
        elif t < 0.74:
            p = ease_in_out((t - 0.50) / 0.24)
            bolt_y = -0.02 + math.sin(min(1.0, p) * math.pi) * 0.48
            washer_y = 0.52 * (1.0 - ease_out_cubic(min(1.0, p * 1.3))) - 0.22
            plate, washer, stress = True, True, "none"
            badge, title, accent, label = "ADD A STEEL WASHER", "Mini Load Bridge", (250, 204, 21), "SLIDING WASHER IN PLACE"
        else:
            p = ease_out_cubic((t - 0.74) / 0.26)
            bolt_y = -0.02 - 0.08 * min(1.0, p * 2.0)
            plate, washer, stress = True, True, "safe"
            pct = (int(100 - 62 * min(1.0, p * 1.6)) // 5) * 5
            badge, title, accent, label = "WITH A WASHER", "Pressure Spreads Wide", (52, 211, 153), f"PEAK STRESS: {pct}% (LOCKED SAFE)"

        if plate:
            draw_cyl_fast(frame, 1.28, -0.62, -0.28, (70, 78, 92), rot_x, rot_y, segments=26, rings=1)
            if stress in ("high", "safe"):
                pulse = 0.5 + 0.5 * math.sin(idx * 0.35)
                ring_r = 0.52 if stress == "high" else 0.94
                col = (60, 60, 255) if stress == "high" else (140, 235, 95)
                rp = np.stack([ring_r * np.cos(ring_angles), np.full(48, -0.265), ring_r * np.sin(ring_angles)], axis=-1).astype(np.float32)
                sr, _ = proj_batch(rp, rot_x, rot_y)
                cv2.polylines(frame, [sr.astype(np.int32)], True, col, int(8 + 6 * pulse), lineType=cv2.LINE_AA)
                for a in np.linspace(0, 2 * math.pi, 6, endpoint=False):
                    rr = ring_r * 0.85
                    pts_a = np.array([[rr * math.cos(a), 0.25 - 0.14 * pulse, rr * math.sin(a)],
                                      [rr * math.cos(a), -0.20, rr * math.sin(a)]], dtype=np.float32)
                    sa, _ = proj_batch(pts_a, rot_x, rot_y)
                    cv2.arrowedLine(frame, (int(sa[0, 0]), int(sa[0, 1])), (int(sa[1, 0]), int(sa[1, 1])), col, 5, tipLength=0.35, line_type=cv2.LINE_AA)

        if washer:
            draw_cyl_fast(frame, 0.84, washer_y, washer_y + 0.12, (235, 192, 68), rot_x, rot_y, segments=26, rings=1)

        draw_cyl_fast(frame, 0.30, bolt_y - 1.15, bolt_y + 0.18, (172, 182, 198), rot_x, rot_y, segments=22, rings=10, threads=7, thread_depth=0.052)
        draw_hex_fast(frame, 0.56, bolt_y + 0.18, bolt_y + 0.54, (205, 212, 224), rot_x, rot_y)
        return draw_hud_overlay(frame, badge, title, accent, label)

    out_mp4 = RENDERS_DIR / f"bolts_washers_3d_{uuid.uuid4().hex[:5]}.mp4"
    print(f"Rendering {int(round(dur * FPS))} vectorized 3D frames -> {out_mp4.name} ...", flush=True)
    pipe_frames_to_mp4(render_frame, dur, out_mp4, voice_wav, ass_path, bed)
    specs = probe_video_specs(out_mp4)
    print(f"\n=== DONE IN {time.time() - t_start:.1f}s ===")
    print(f"Output MP4 : {out_mp4}")
    print(f"Resolution : {specs.get('width')}x{specs.get('height')} @ {specs.get('fps')} fps")
    print(f"Duration   : {specs.get('duration_sec')}s | {specs.get('size_bytes', 0)/(1024*1024):.2f} MB")
    print(f"Codecs     : {specs.get('video_codec')} / {specs.get('audio_codec')} (has_audio={specs.get('has_audio')})")


if __name__ == "__main__":
    main()
