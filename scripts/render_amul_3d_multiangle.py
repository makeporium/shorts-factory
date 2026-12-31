"""Multi-angle 3D motion-graphics renderer for "How Amul Became India's Dairy Giant".
Reuses the mastered single-voice en-US-BrianMultilingualNeural audio (-14 LUFS)
so you can directly compare: v1 text cards -> v2 real photos -> v3 fast cuts -> v4 multi-angle 3D.
"""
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

LIGHT = np.array([0.45, 0.60, 0.66], dtype=np.float32)
LIGHT /= np.linalg.norm(LIGHT)


def proj(pts: np.ndarray, rx: float, ry: float, cam_dist: float = 7.0, scale: float = 1320.0, off_y: float = 0.0):
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    m_ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float32)
    m_rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float32)
    rot = pts @ (m_rx @ m_ry).T
    z = np.clip(rot[..., 2] + cam_dist, 0.6, 50.0)
    px = (rot[..., 0] / z) * scale + WIDTH * 0.5
    py = (-rot[..., 1] / z) * scale + HEIGHT * 0.43 + off_y
    return np.stack([px, py], axis=-1), rot


def draw_box_3d(frame, center, size, rgb, rx, ry, cam_dist=7.0):
    cx, cy, cz = center
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    verts = np.array([
        [cx - hx, cy - hy, cz - hz], [cx + hx, cy - hy, cz - hz],
        [cx + hx, cy + hy, cz - hz], [cx - hx, cy + hy, cz - hz],
        [cx - hx, cy - hy, cz + hz], [cx + hx, cy - hy, cz + hz],
        [cx + hx, cy + hy, cz + hz], [cx - hx, cy + hy, cz + hz],
    ], dtype=np.float32)
    faces_idx = [
        (0, 1, 2, 3), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (0, 3, 7, 4), (1, 2, 6, 5),
    ]
    scr, rot = proj(verts, rx, ry, cam_dist=cam_dist)
    b0, g0, r0 = rgb[2], rgb[1], rgb[0]
    quads = []
    for fi in faces_idx:
        p = rot[list(fi)]
        s = scr[list(fi)].astype(np.int32)
        n = np.cross(p[1] - p[0], p[3] - p[0])
        n /= (float(np.linalg.norm(n)) or 1.0)
        sh = 0.28 + 0.72 * abs(float(np.dot(n, LIGHT)))
        quads.append((float(p[:, 2].mean()), s, (int(min(255, b0 * sh)), int(min(255, g0 * sh)), int(min(255, r0 * sh)))))
    quads.sort(key=lambda x: x[0], reverse=True)
    for _, poly, col in quads:
        cv2.fillConvexPoly(frame, poly, col, lineType=cv2.LINE_AA)
        cv2.polylines(frame, [poly], True, (28, 32, 40), 1, lineType=cv2.LINE_AA)


def draw_cyl_3d(frame, center_xz, radius, y0, y1, rgb, rx, ry, cam_dist=7.0, segs=20):
    cx, cz = center_xz
    ang = np.linspace(0, 2 * math.pi, segs + 1, dtype=np.float32)
    bot = np.stack([cx + radius * np.cos(ang), np.full(segs + 1, y0), cz + radius * np.sin(ang)], axis=-1)
    top = np.stack([cx + radius * np.cos(ang), np.full(segs + 1, y1), cz + radius * np.sin(ang)], axis=-1)
    sb, rb = proj(bot, rx, ry, cam_dist=cam_dist)
    st, rt = proj(top, rx, ry, cam_dist=cam_dist)
    b0, g0, r0 = rgb[2], rgb[1], rgb[0]
    quads = []
    for i in range(segs):
        poly = np.array([sb[i], sb[i + 1], st[i + 1], st[i]], dtype=np.int32)
        n = np.cross(rb[i + 1] - rb[i], rt[i] - rb[i])
        n /= (float(np.linalg.norm(n)) or 1.0)
        sh = 0.30 + 0.70 * abs(float(np.dot(n, LIGHT)))
        depth = float((rb[i, 2] + rb[i + 1, 2] + rt[i, 2] + rt[i + 1, 2]) * 0.25)
        quads.append((depth, poly, (int(min(255, b0 * sh)), int(min(255, g0 * sh)), int(min(255, r0 * sh)))))
    # top cap
    quads.append((float(rt[:-1, 2].mean()), st[:-1].astype(np.int32), (int(b0 * 0.95), int(g0 * 0.95), int(r0 * 0.95))))
    quads.sort(key=lambda x: x[0], reverse=True)
    for _, poly, col in quads:
        cv2.fillConvexPoly(frame, poly, col, lineType=cv2.LINE_AA)


def main():
    t0 = time.time()
    ensure_directories()
    ffmpeg = find_ffmpeg()

    voice_wav = AUDIO_DIR / "amul_brian_master_4ddd2.wav"
    ass_path = AUDIO_DIR / "amul_yt_4ddd2_captions.ass"
    dur = probe_media_duration(voice_wav) or 38.96

    tmp = TEMP_DIR / f"amul3d_{uuid.uuid4().hex[:4]}"
    tmp.mkdir(parents=True, exist_ok=True)
    bed = tmp / "bed.wav"
    expr = (
        "0.025*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*0.6*t))"
        "+0.018*sin(2*PI*164.81*t)"
        "+0.012*sin(2*PI*220*t)*(0.65+0.35*sin(2*PI*1.2*t))"
    )
    fade_out = max(0.5, dur - 1.5)
    subprocess.run(
        [ffmpeg, "-y", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={dur + 1:.2f}",
         "-af", f"lowpass=f=400,afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out:.2f}:d=1.5",
         "-ac", "2", str(bed)],
        check=True, capture_output=True,
    )

    base_bg = make_studio_backdrop()

    def render_frame(idx: int, total: int) -> np.ndarray:
        t = idx / max(1, total - 1)
        frame = base_bg.copy()

        # 6 DISTINCT camera angles & 3D explainer visuals
        if t < 0.17:
            # Angle 1: Low Hero — milk cans losing value to middlemen
            p = ease_out_cubic(t / 0.17)
            rx, ry, cd = 0.24, -0.5 + p * 0.9, 6.4
            badge, title, accent, label = "1946 • ANAND, GUJARAT", "Middlemen Took Profits", (248, 113, 113), "UNFAIR PRICING FOR FARMERS"
            # Base floor
            draw_box_3d(frame, (0, -0.85, 0), (3.4, 0.12, 2.8), (52, 58, 70), rx, ry, cd)
            # 3 farmer milk cans on left
            for i, z in enumerate([-0.65, 0.0, 0.65]):
                draw_cyl_3d(frame, (-0.85, z), 0.26, -0.78, -0.78 + 0.72 + 0.12 * math.sin(idx * 0.15 + i), (215, 222, 232), rx, ry, cd)
            # Giant middleman block on right taking flow
            draw_box_3d(frame, (0.95, -0.15, 0), (0.72, 1.25 * (0.6 + 0.4 * p), 0.72), (225, 75, 75), rx, ry, cd)
            # Animated red arrows draining from farmers -> middleman
            flow = (idx % 24) / 24.0
            for z in [-0.65, 0.0, 0.65]:
                a = np.array([[-0.55, -0.35, z], [0.55, -0.25, 0.0]], dtype=np.float32)
                sa, _ = proj(a, rx, ry, cd)
                cv2.line(frame, (int(sa[0, 0]), int(sa[0, 1])), (int(sa[1, 0]), int(sa[1, 1])), (70, 70, 240), 4, lineType=cv2.LINE_AA)
                px = int(sa[0, 0] + (sa[1, 0] - sa[0, 0]) * flow)
                py = int(sa[0, 1] + (sa[1, 1] - sa[0, 1]) * flow)
                cv2.circle(frame, (px, py), 10, (90, 95, 255), -1, lineType=cv2.LINE_AA)

        elif t < 0.34:
            # Angle 2: High Top-Down Orbital — Cooperative hub-and-spoke network
            p = ease_in_out((t - 0.17) / 0.17)
            rx, ry, cd = 0.88 - 0.15 * p, p * 1.4, 7.2
            badge, title, accent, label = "THE COOPERATIVE IDEA", "Farmers Joined Together", (250, 204, 21), "DIRECT HUB: ANAND MODEL"
            draw_cyl_3d(frame, (0, 0), 0.58, -0.35, 0.45, (240, 185, 45), rx, ry, cd, segs=24)
            flow = (idx % 20) / 20.0
            for k in range(10):
                ang = k * (2 * math.pi / 10)
                nx, nz = 1.65 * math.cos(ang), 1.65 * math.sin(ang)
                pts = np.array([[nx, 0.0, nz], [0.0, 0.05, 0.0]], dtype=np.float32)
                sp, _ = proj(pts, rx, ry, cd)
                cv2.line(frame, (int(sp[0, 0]), int(sp[0, 1])), (int(sp[1, 0]), int(sp[1, 1])), (80, 190, 245), 3, lineType=cv2.LINE_AA)
                mx = int(sp[0, 0] + (sp[1, 0] - sp[0, 0]) * flow)
                my = int(sp[0, 1] + (sp[1, 1] - sp[0, 1]) * flow)
                cv2.circle(frame, (mx, my), 8, (60, 225, 255), -1, lineType=cv2.LINE_AA)
                draw_cyl_3d(frame, (nx, nz), 0.18, -0.30, 0.15, (210, 220, 232), rx, ry, cd, segs=12)

        elif t < 0.52:
            # Angle 3: Side Isometric Comparison — Before vs After cutting middlemen
            p = ease_out_cubic((t - 0.34) / 0.18)
            rx, ry, cd = 0.32, 0.45 - 0.85 * p, 6.8
            badge, title, accent, label = "PROFITS REDIRECTED", "No Middlemen Split", (52, 211, 153), "VALUE RETURNED TO FARMERS"
            draw_box_3d(frame, (0, -0.95, 0), (3.4, 0.12, 2.2), (52, 58, 70), rx, ry, cd)
            # Before (short farmer bar + tall red middleman bar)
            draw_box_3d(frame, (-0.95, -0.88 + 0.32, 0), (0.55, 0.64, 0.55), (140, 150, 165), rx, ry, cd)
            draw_box_3d(frame, (-0.30, -0.88 + 0.72, 0), (0.55, 1.44, 0.55), (225, 75, 75), rx, ry, cd)
            # After (tall green/gold farmer bar growing smoothly)
            h_after = 0.4 + 1.55 * p
            draw_box_3d(frame, (0.85, -0.88 + h_after * 0.5, 0), (0.78, h_after, 0.78), (48, 208, 138), rx, ry, cd)

        elif t < 0.70:
            # Angle 4: Sweeping 3D Bar Chart — Operation Flood (1970 -> #1 Producer)
            p = ease_out_cubic((t - 0.52) / 0.18)
            rx, ry, cd = 0.36, -0.65 + 1.3 * p, 7.6
            badge, title, accent, label = "1970 • OPERATION FLOOD", "World's #1 Milk Producer", (56, 189, 248), "SCALED ACROSS INDIA"
            draw_box_3d(frame, (0, -1.0, 0), (3.8, 0.12, 2.0), (50, 56, 68), rx, ry, cd)
            heights = [0.45, 0.92, 1.45, 2.05]
            colors = [(120, 135, 160), (56, 189, 248), (245, 185, 55), (52, 211, 153)]
            xs = [-1.25, -0.42, 0.42, 1.25]
            for i in range(4):
                prog = ease_out_cubic(max(0.0, min(1.0, p * 1.4 - i * 0.18)))
                hh = max(0.08, heights[i] * prog)
                draw_box_3d(frame, (xs[i], -0.94 + hh * 0.5, 0), (0.52, hh, 0.52), colors[i], rx, ry, cd)

        elif t < 0.88:
            # Angle 5: Close-Up Orbit — Millions of farmers rotating as one giant force
            p = ease_in_out((t - 0.70) / 0.18)
            rx, ry, cd = 0.48, p * 2.8, 6.8
            badge, title, accent, label = "COLLECTIVE SCALE", "Small Farmers, Global Brand", (250, 204, 21), "MILLIONS WORKING AS ONE"
            # Central core
            draw_cyl_3d(frame, (0, 0), 0.52, -0.55, 0.65, (240, 185, 45), rx, ry, cd, segs=22)
            # Two counter-rotating rings of farmer nodes
            for r_idx, (rad, y_lvl, cnt, col) in enumerate([
                (1.15, -0.05, 8, (56, 189, 248)),
                (1.75, 0.25, 12, (52, 211, 153)),
            ]):
                for k in range(cnt):
                    ang = k * (2 * math.pi / cnt) + idx * (0.04 if r_idx == 0 else -0.025)
                    draw_cyl_3d(frame, (rad * math.cos(ang), rad * math.sin(ang)), 0.14, y_lvl - 0.22, y_lvl + 0.22, col, rx, ry, cd, segs=12)

        else:
            # Angle 6: Hero Pull-Back — Golden emblem stack closing shot
            p = ease_out_cubic((t - 0.88) / 0.12)
            rx, ry, cd = 0.34, 0.2 + p * 1.1, 6.6 + p * 0.8
            badge, title, accent, label = "BUSINESS STORIES", "The Amul Model", (250, 204, 21), "FOLLOW FOR MORE STORIES"
            draw_cyl_3d(frame, (0, 0), 1.25, -0.75, -0.55, (58, 66, 80), rx, ry, cd, segs=24)
            draw_cyl_3d(frame, (0, 0), 0.90, -0.55, -0.22, (245, 185, 55), rx, ry, cd, segs=24)
            draw_cyl_3d(frame, (0, 0), 0.56, -0.22, 0.38, (250, 215, 100), rx, ry, cd, segs=24)

        return draw_hud_overlay(frame, badge, title, accent, label)

    out_mp4 = RENDERS_DIR / f"amul_3d_multiangle_{uuid.uuid4().hex[:5]}.mp4"
    print(f"Rendering {int(round(dur * FPS))} multi-angle 3D frames -> {out_mp4.name} ...", flush=True)
    pipe_frames_to_mp4(render_frame, dur, out_mp4, voice_wav, ass_path, bed)
    specs = probe_video_specs(out_mp4)
    print(f"\n=== DONE IN {time.time() - t0:.1f}s ===")
    print(f"Output MP4 : {out_mp4}")
    print(f"Resolution : {specs.get('width')}x{specs.get('height')} @ {specs.get('fps')} fps")
    print(f"Duration   : {specs.get('duration_sec')}s | {specs.get('size_bytes', 0)/(1024*1024):.2f} MB")
    print(f"Codecs     : {specs.get('video_codec')} / {specs.get('audio_codec')} (has_audio={specs.get('has_audio')})")


if __name__ == "__main__":
    main()
