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
    # Escape colon after drive letter (C:/... -> C\\:/...)
    s = s.replace(":", "\\:")
    s = s.replace("'", "\\'")
    return s


def _render_scene_clip(
    ffmpeg: str,
    asset_path: Path,
    media_type: str,
    duration_sec: float,
    output_mp4: Path,
    scene_index: int,
    transition_type: str = "cross_dissolve",
) -> None:
    """Render a single 1080x1920 30fps normalized scene segment with motion."""
    dur = max(1.5, float(duration_sec))
    frames = max(45, int(round(dur * FPS)))

    fade_in = "fade=t=in:st=0:d=0.35," if transition_type in ("fade", "cross_dissolve") and scene_index > 0 else ""
    fade_out_start = max(0.2, dur - 0.30)
    fade_out = f",fade=t=out:st={fade_out_start:.2f}:d=0.30" if transition_type == "fade" else ""

    if media_type in ("image", "graphic"):
        # Smooth subtle Ken Burns zoom (alternating zoom-in / zoom-out)
        if scene_index % 2 == 0:
            zp = f"zoompan=z='min(zoom+0.0008,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        else:
            zp = f"zoompan=z='if(lte(zoom,1.0),1.07,max(1.001,zoom-0.0008))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
        vf = (
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},"
            f"{zp},"
            f"{fade_in}format=yuv420p{fade_out}"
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
            "-crf", "20",
            "-an",
            str(output_mp4),
        ]
    else:
        # Stock video clip — scale & crop cleanly to 9:16 without stretching
        vf = (
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},"
            f"fps={FPS},"
            f"{fade_in}format=yuv420p{fade_out}"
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
            "-crf", "20",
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
    Assemble scenes, narration audio, optional background music, and ASS captions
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
        for idx, sc in enumerate(scenes):
            asset = Path(sc["asset_path"])
            if not asset.exists():
                raise FileNotFoundError(f"Scene {idx + 1} asset missing: {asset}")
            seg = job_tmp / f"seg_{idx:02d}.mp4"
            _render_scene_clip(
                ffmpeg=ffmpeg,
                asset_path=asset,
                media_type=sc.get("media_type", "graphic"),
                duration_sec=float(sc["duration_sec"]),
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

        # 3. Mux narration (+ optional music) + burn ASS captions
        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        final_cmd = [ffmpeg, "-y", "-i", str(merged_video), "-i", str(audio_path)]

        filter_parts: List[str] = []
        if music_path and music_path.exists():
            final_cmd.extend(["-stream_loop", "-1", "-i", str(music_path)])
            filter_parts.append("[1:a]volume=1.0[narr];[2:a]volume=0.14[bgm];[narr][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]")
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
            "-crf", "20",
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
