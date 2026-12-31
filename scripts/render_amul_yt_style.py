"""Fast-cut YouTube Shorts style renderer for the Amul test video:
- Single consistent voice: en-US-BrianMultilingualNeural (already synthesized)
- Broadcast YT audio chain: silence trim, presence EQ, compression, -14 LUFS
- Dynamic full-bleed camera moves (~2.6s cuts instead of 8s static slides)
- Punchy 2-word pop captions (Shorts style)
- Subtle rhythmic ambient underscore
"""
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database.session import SessionLocal
from app.models.entities import Script, Video
from app.core.config import AUDIO_DIR, RENDERS_DIR, TEMP_DIR, ensure_directories
from app.core.tools import find_ffmpeg
from app.services.voice.tts import probe_media_duration, probe_video_specs
from app.services.captions.engine import build_phrase_cues, save_captions_bundle

WIDTH, HEIGHT, FPS = 1080, 1920, 30


def _esc_ass(p: Path) -> str:
    return p.resolve().as_posix().replace(":", "\\:").replace("'", "\\'")


def _master_voice_for_youtube(ffmpeg: str, in_mp3: Path, out_wav: Path) -> float:
    """Broadcast vocal chain: tighten pauses, add warmth/presence, compress, hit -14 LUFS."""
    af = (
        "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-38dB,"
        "highpass=f=85,"
        "equalizer=f=180:t=q:w=1.2:g=2.5,"
        "equalizer=f=3200:t=q:w=1.5:g=3.0,"
        "acompressor=threshold=-18dB:ratio=3:attack=5:release=60:makeup=2.5,"
        "loudnorm=I=-14:TP=-1.0:LRA=9"
    )
    cmd = [ffmpeg, "-y", "-i", str(in_mp3), "-af", af, "-ar", "48000", "-ac", "2", str(out_wav)]
    subprocess.run(cmd, check=True, capture_output=True)
    return probe_media_duration(out_wav) or 40.0


def _render_dynamic_shot(ffmpeg: str, img_path: Path, dur: float, out_mp4: Path, shot_idx: int) -> None:
    """Full-bleed 9:16 kinetic camera move (no floating PPT card!)."""
    frames = max(30, int(round(dur * FPS)))
    mode = shot_idx % 4
    if mode == 0:
        # Punchy push-in
        zp = f"zoompan=z='min(1.0+0.18*(on/{frames}),1.22)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif mode == 1:
        # Slow pull-out reveal
        zp = f"zoompan=z='max(1.20-0.16*(on/{frames}),1.02)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif mode == 2:
        # Smooth left-to-right drift while zoomed
        zp = f"zoompan=z='1.18':x='(iw-iw/zoom)*(on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    else:
        # Smooth right-to-left drift while zoomed
        zp = f"zoompan=z='1.18':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"

    vf = (
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        f"eq=contrast=1.10:saturation=1.12:brightness=-0.04,"
        f"{zp},"
        f"vignette=PI/6,"
        f"format=yuv420p"
    )
    cmd = [
        ffmpeg, "-y",
        "-loop", "1",
        "-i", str(img_path),
        "-vf", vf,
        "-t", f"{dur:.3f}",
        "-r", str(FPS),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "19",
        "-an",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-500:])


def _generate_doc_bed(ffmpeg: str, dur: float, out_wav: Path) -> Path:
    expr = (
        "0.028*sin(2*PI*110*t)*(0.65+0.35*sin(2*PI*0.5*t))"
        "+0.020*sin(2*PI*164.81*t)"
        "+0.014*sin(2*PI*220*t)*(0.6+0.4*sin(2*PI*1.0*t))"
    )
    fade_out = max(0.5, dur - 1.5)
    af = f"lowpass=f=420,afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out:.2f}:d=1.5"
    subprocess.run(
        [ffmpeg, "-y", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={dur:.2f}", "-af", af, "-ac", "2", str(out_wav)],
        check=True,
        capture_output=True,
    )
    return out_wav


def main():
    ensure_directories()
    ffmpeg = find_ffmpeg()
    voice_mp3 = TEMP_DIR / "test_en-US-BrianMultilingualNeural.mp3"
    if not voice_mp3.exists():
        raise FileNotFoundError(f"Missing voice file: {voice_mp3}")

    db = SessionLocal()
    tmp = None
    try:
        script = db.query(Script).order_by(Script.id.asc()).first()
        assets = [sc.selected_asset.file_path for sc in script.scenes if sc.selected_asset and Path(sc.selected_asset.file_path).exists()]
        if not assets:
            raise RuntimeError("No real image assets found on Script #1.")

        job_id = uuid.uuid4().hex[:5]
        tmp = TEMP_DIR / f"yt_render_{job_id}"
        tmp.mkdir(parents=True, exist_ok=True)

        # 1. Master single consistent voice to YouTube -14 LUFS
        master_wav = AUDIO_DIR / f"amul_brian_master_{job_id}.wav"
        dur = _master_voice_for_youtube(ffmpeg, voice_mp3, master_wav)
        print(f"Mastered Brian voiceover: {dur:.2f}s (single consistent voice, -14 LUFS)")

        # 2. Fast pacing: cut every ~2.6 seconds across the real photographs (NO 8-second slides!)
        target_shot = 2.6
        num_shots = max(len(assets) * 2, int(round(dur / target_shot)))
        shot_dur = dur / num_shots
        print(f"Cutting {num_shots} dynamic full-bleed shots (~{shot_dur:.2f}s each)")

        segs = []
        for i in range(num_shots):
            img = Path(assets[i % len(assets)])
            seg = tmp / f"shot_{i:02d}.mp4"
            _render_dynamic_shot(ffmpeg, img, shot_dur, seg, i)
            segs.append(seg)

        concat_txt = tmp / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in segs), encoding="utf-8")
        merged = tmp / "merged.mp4"
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(merged)],
            check=True,
            capture_output=True,
        )

        # 3. Punchy 2-word YouTube Shorts captions
        cues = build_phrase_cues([], fallback_text=script.full_text, total_duration_sec=dur, words_per_cue=2)
        cap_style = {
            "font_family": "Inter",
            "font_size": 70,
            "primary_color": "#FFFFFF",
            "highlight_color": "#FACC15",
            "outline_color": "#000000",
            "outline_width": 6,
            "background_box": False,
            "safe_margin_bottom": 520,
            "animation": "pop",
        }
        bundle = save_captions_bundle(cues, AUDIO_DIR, f"amul_yt_{job_id}", style_config=cap_style)

        # 4. Subtle rhythmic bed + final mux
        bed = _generate_doc_bed(ffmpeg, dur + 1.0, tmp / "bed.wav")
        out_mp4 = RENDERS_DIR / f"amul_yt_style_{job_id}.mp4"
        ass_esc = _esc_ass(Path(bundle["ass_path"]))

        fc = (
            f"[0:v]ass='{ass_esc}'[vout];"
            f"[1:a]volume=1.0[narr];"
            f"[2:a]volume=0.22[bgm];"
            f"[narr][bgm]amix=inputs=2:duration=first:dropout_transition=1[aout]"
        )
        cmd = [
            ffmpeg, "-y",
            "-i", str(merged),
            "-i", str(master_wav),
            "-stream_loop", "-1", "-i", str(bed),
            "-filter_complex", fc,
            "-map", "[vout]",
            "-map", "[aout]",
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "19",
            "-pix_fmt", "yuv420p",
            "-r", str(FPS),
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "48000",
            "-shortest",
            "-movflags", "+faststart",
            str(out_mp4),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr[-600:])

        specs = probe_video_specs(out_mp4)
        video = db.query(Video).filter(Video.script_id == script.id).order_by(Video.id.desc()).first()
        if video:
            video.voiceover_path = str(master_wav)
            video.captions_path = bundle["ass_path"]
            video.output_path = str(out_mp4)
            video.duration_sec = specs.get("duration_sec") or dur
            video.status = "awaiting_approval"
            db.commit()

        print("\n=== YOUTUBE-STYLE SHORT COMPLETE ===")
        print(f"Output MP4 : {out_mp4}")
        print(f"Resolution : {specs.get('width')}x{specs.get('height')} @ {specs.get('fps')} fps")
        print(f"Duration   : {specs.get('duration_sec')}s | Shots: {num_shots} (~{shot_dur:.2f}s/cut)")
        print(f"Voice      : en-US-BrianMultilingualNeural (single consistent, -14 LUFS)")
        print(f"Size       : {specs.get('size_bytes', 0) / (1024 * 1024):.2f} MB")
    finally:
        if tmp and tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
        db.close()


if __name__ == "__main__":
    main()
