import shutil
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.core.tools import find_ffmpeg
from app.core.config import TEMP_DIR
from app.services.voice.tts import probe_video_specs

WIDTH = 1080
HEIGHT = 1920
FPS = 30


def _escape_ffmpeg_filter_path(path: Path) -> str:
    """Escape a Windows path cleanly for FFmpeg's ass/subtitles filter."""
    s = path.resolve().as_posix()
    s = s.replace(":", "\\:")
    s = s.replace("'", "\\'")
    return s


def _generate_ambient_bed(ffmpeg: str, duration_sec: float, out_wav: Path) -> Optional[Path]:
    """Generate a subtle, warm documentary pad underscore locally using FFmpeg (100% royalty-free)."""
    dur = max(5.0, float(duration_sec))
    # Soft warm A-minor ambient drone pad with gentle low-pass and fade in/out
    expr = (
        "0.035*sin(2*PI*110*t)"
        "+0.025*sin(2*PI*164.81*t)"
        "+0.018*sin(2*PI*220*t)"
        "+0.012*sin(2*PI*261.63*t)"
    )
    fade_out_st = max(0.5, dur - 2.0)
    af = f"lowpass=f=480,aecho=0.8:0.7:60:0.25,afade=t=in:st=0:d=1.5,afade=t=out:st={fade_out_st:.2f}:d=2.0"
    cmd = [
        ffmpeg, "-y",
        "-f", "lavfi",
        "-i", f"aevalsrc='{expr}':s=48000:d={dur:.2f}",
        "-af", af,
        "-ac", "2",
        str(out_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 0:
        return out_wav
    return None


def _render_scene_clip(
    ffmpeg: str,
    asset_path: Path,
    media_type: str,
    duration_sec: float,
    output_mp4: Path,
    scene_index: int,
    transition_type: str = "cross_dissolve",
) -> None:
    """
    Render a single 1080x1920 30fps documentary scene segment.
    - Real photos/images use a cinematic blurred-backdrop 9:16 composite + subtle Ken Burns zoom
      so faces/subjects are never awkwardly cropped off!
    - Stock videos scale & crop cleanly to 9:16 without stretching.
    """
    dur = max(1.5, float(duration_sec))
    frames = max(45, int(round(dur * FPS)))

    fade_in = "fade=t=in:st=0:d=0.40" if scene_index > 0 else "fade=t=in:st=0:d=0.30"
    fade_out_start = max(0.2, dur - 0.30)
    fade_out = f"fade=t=out:st={fade_out_start:.2f}:d=0.30"

    if media_type == "image":
        # Cinematic documentary photo composite:
        #   [bg] full-bleed blurred, darkened copy filling 1080x1920
        #   [fg] sharp photo scaled nicely to fit width/height with gentle Ken Burns zoom + subtle contrast grade
        if scene_index % 2 == 0:
            zp = f"zoompan=z='min(zoom+0.0007,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        else:
            zp = f"zoompan=z='if(lte(zoom,1.0),1.07,max(1.001,zoom-0.0007))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"

        fc = (
            f"[0:v]split=2[bgsrc][fgsrc];"
            f"[bgsrc]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},boxblur=28:4,eq=brightness=-0.38:saturation=0.75[bg];"
            f"[fgsrc]scale={WIDTH}:1280:force_original_aspect_ratio=decrease,"
            f"eq=contrast=1.07:saturation=1.05[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2-90[comp];"
            f"[comp]{zp},vignette=PI/5,{fade_in},{fade_out},format=yuv420p[vout]"
        )
        cmd = [
            ffmpeg, "-y",
            "-loop", "1",
            "-i", str(asset_path),
            "-filter_complex", fc,
            "-map", "[vout]",
            "-t", f"{dur:.3f}",
            "-r", str(FPS),
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "19",
            "-an",
            str(output_mp4),
        ]
    elif media_type == "graphic":
        if scene_index % 2 == 0:
            zp = f"zoompan=z='min(zoom+0.0006,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        else:
            zp = f"zoompan=z='if(lte(zoom,1.0),1.06,max(1.001,zoom-0.0006))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        vf = (
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},{zp},{fade_in},{fade_out},format=yuv420p"
        )
        cmd = [
            ffmpeg, "-y",
            "-loop", "1",
            "-i", str(asset_path),
            "-vf", vf,
            "-t", f"{dur:.3f}",
            "-r", str(FPS),
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "19",
            "-an",
            str(output_mp4),
        ]
    else:
        vf = (
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},"
            f"eq=contrast=1.06:saturation=1.05,"
            f"fps={FPS},{fade_in},{fade_out},format=yuv420p"
        )
        cmd = [
            ffmpeg, "-y",
            "-stream_loop", "-1",
            "-i", str(asset_path),
            "-vf", vf,
            "-t", f"{dur:.3f}",
            "-r", str(FPS),
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "19",
            "-an",
            str(output_mp4),
        ]

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0 or not output_mp4.exists():
        raise RuntimeError(f"Scene {scene_index + 1} render failed: {proc.stderr[-600:]}")


def render_short_video(
    scenes: List[Dict[str, Any]],
    audio_path: Path,
    captions_ass_path: Optional[Path],
    output_mp4: Path,
    music_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Assemble scenes, narration audio, subtle documentary music bed, and ASS captions
    into a final 1080x1920, 30 FPS, H.264/AAC MP4 Short.
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not found. Install FFmpeg or imageio-ffmpeg.")
    if not scenes:
        raise ValueError("Cannot render video with zero scenes.")
    if not audio_path.exists():
        raise FileNotFoundError(f"Narration audio not found: {audio_path}")

    job_tmp = TEMP_DIR / f"render_{output_mp4.stem}"
    if job_tmp.exists():
        shutil.rmtree(job_tmp, ignore_errors=True)
    job_tmp.mkdir(parents=True, exist_ok=True)

    try:
        # 1. Render each scene clip
        segment_paths: List[Path] = []
        total_dur = 0.0
        for idx, sc in enumerate(scenes):
            asset = Path(sc["asset_path"])
            if not asset.exists():
                raise FileNotFoundError(f"Scene {idx + 1} asset missing: {asset}")
            seg = job_tmp / f"seg_{idx:02d}.mp4"
            dur = float(sc["duration_sec"])
            total_dur += dur
            _render_scene_clip(
                ffmpeg=ffmpeg,
                asset_path=asset,
                media_type=sc.get("media_type", "image"),
                duration_sec=dur,
                output_mp4=seg,
                scene_index=idx,
                transition_type=sc.get("transition_type", "cross_dissolve"),
            )
            segment_paths.append(seg)

        # 2. Concatenate normalized segments
        concat_list = job_tmp / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in segment_paths),
            encoding="utf-8",
        )
        merged_video = job_tmp / "merged.mp4"
        concat_cmd = [
            ffmpeg, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            str(merged_video),
        ]
        proc = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not merged_video.exists():
            raise RuntimeError(f"Segment concat failed: {proc.stderr[-500:]}")

        # 3. Prepare subtle music bed if none supplied
        effective_music = music_path if (music_path and music_path.exists()) else _generate_ambient_bed(
            ffmpeg, total_dur + 2.0, job_tmp / "ambient_bed.wav"
        )

        # 4. Mux narration + ducked music + burned ASS captions
        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        final_cmd = [ffmpeg, "-y", "-i", str(merged_video), "-i", str(audio_path)]

        filter_parts: List[str] = []
        if effective_music and effective_music.exists():
            final_cmd.extend(["-stream_loop", "-1", "-i", str(effective_music)])
            filter_parts.append("[1:a]volume=1.05[narr];[2:a]volume=0.28[bgm];[narr][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]")
            audio_map = "[aout]"
        else:
            audio_map = "1:a"

        video_map = "0:v"
        if captions_ass_path and captions_ass_path.exists():
            ass_escaped = _escape_ffmpeg_filter_path(captions_ass_path)
            filter_parts.append(f"[0:v]ass='{ass_escaped}'[vout]")
            video_map = "[vout]"

        if filter_parts:
            final_cmd.extend(["-filter_complex", ";".join(filter_parts)])

        final_cmd.extend([
            "-map", video_map,
            "-map", audio_map,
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
            str(output_mp4),
        ])

        proc = subprocess.run(final_cmd, capture_output=True, text=True, timeout=300)
        if proc.returncode != 0 or not output_mp4.exists():
            raise RuntimeError(f"Final MP4 render failed: {proc.stderr[-800:]}")

        specs = probe_video_specs(output_mp4)
        return {
            "command": " ".join(final_cmd),
            "output_path": str(output_mp4),
            "specs": specs,
        }
    finally:
        shutil.rmtree(job_tmp, ignore_errors=True)
