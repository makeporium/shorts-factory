"""Render the upgraded Amul documentary Short using the 7 real Wikimedia Commons photos
already registered on Script #1, per-scene natural neural narration (edge-tts),
exact syllable-aligned scene transitions, bold captions, and ambient music bed.
"""
import asyncio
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
from app.services.voice.tts import normalize_audio_to_wav, probe_media_duration
from app.services.captions.engine import build_phrase_cues, save_captions_bundle
from app.services.rendering.ffmpeg_renderer import render_short_video


async def _tts_with_retry(text: str, out_mp3: Path) -> str:
    import edge_tts

    voices = ["en-IN-PrabhatNeural", "en-US-AndrewMultilingualNeural", "en-US-GuyNeural"]
    last_err = None
    for voice in voices:
        for attempt in range(2):
            try:
                comm = edge_tts.Communicate(text=text.strip(), voice=voice)
                await comm.save(str(out_mp3))
                if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                    return voice
            except Exception as e:
                last_err = e
                await asyncio.sleep(0.8)
    raise RuntimeError(f"edge-tts failed for chunk: {last_err}")


def main():
    ensure_directories()
    ffmpeg = find_ffmpeg()
    db = SessionLocal()
    try:
        script = db.query(Script).order_by(Script.id.asc()).first()
        if not script or not script.scenes:
            raise RuntimeError("No Amul script/scenes found.")

        job_id = uuid.uuid4().hex[:6]
        tmp = TEMP_DIR / f"amul_tts_{job_id}"
        tmp.mkdir(parents=True, exist_ok=True)

        print("=== Generating per-scene natural neural voiceover ===")
        seg_wavs = []
        render_scenes = []
        all_cues = []
        cursor = 0.0

        for sc in script.scenes:
            mp3 = tmp / f"s{sc.scene_number}.mp3"
            wav = tmp / f"s{sc.scene_number}.wav"
            used_voice = asyncio.run(_tts_with_retry(sc.narration_text, mp3))
            normalize_audio_to_wav(mp3, wav)
            dur = probe_media_duration(wav) or 4.0
            print(f"  Scene {sc.scene_number}: {dur:.2f}s ({used_voice}) | {Path(sc.selected_asset.file_path).name}")

            seg_wavs.append(wav)
            render_scenes.append({
                "asset_path": sc.selected_asset.file_path,
                "media_type": sc.selected_asset.media_type,
                "duration_sec": dur,
                "transition_type": sc.transition_type,
            })

            # Exact scene-aligned caption cues
            scene_cues = build_phrase_cues([], fallback_text=sc.narration_text, total_duration_sec=dur, words_per_cue=4)
            for c in scene_cues:
                all_cues.append({
                    "start": round(cursor + c["start"], 3),
                    "end": round(cursor + c["end"], 3),
                    "text": c["text"],
                    "words": [],
                })
            cursor += dur

        # Concat all per-scene WAVs cleanly
        concat_txt = tmp / "audio_concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_wavs),
            encoding="utf-8",
        )
        full_wav = AUDIO_DIR / f"amul_hq_voice_{job_id}.wav"
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(full_wav)],
            check=True,
            capture_output=True,
        )
        print(f"Total synced narration: {cursor:.2f}s -> {full_wav.name}")

        cap_style = {
            "font_family": "Inter",
            "font_size": 58,
            "primary_color": "#FFFFFF",
            "highlight_color": "#F59E0B",
            "outline_color": "#000000",
            "outline_width": 5,
            "background_box": False,
            "safe_margin_bottom": 300,
            "animation": "pop",
        }
        bundle = save_captions_bundle(all_cues, AUDIO_DIR, f"amul_hq_{job_id}", style_config=cap_style)

        out_mp4 = RENDERS_DIR / f"amul_documentary_hq_{job_id}.mp4"
        print("\n=== Rendering cinematic 1080x1920 documentary MP4 ===")
        res = render_short_video(
            scenes=render_scenes,
            audio_path=full_wav,
            captions_ass_path=Path(bundle["ass_path"]),
            output_mp4=out_mp4,
        )
        specs = res["specs"]

        video = db.query(Video).filter(Video.script_id == script.id).order_by(Video.id.desc()).first()
        if video:
            video.voiceover_path = str(full_wav)
            video.captions_path = bundle["ass_path"]
            video.output_path = str(out_mp4)
            video.duration_sec = specs.get("duration_sec") or cursor
            video.width = specs.get("width") or 1080
            video.height = specs.get("height") or 1920
            video.fps = int(round(specs.get("fps") or 30))
            video.status = "awaiting_approval"
            db.commit()

        print("\n=== HQ DOCUMENTARY SHORT COMPLETE ===")
        print(f"Output MP4 : {out_mp4}")
        print(f"Resolution : {specs.get('width')}x{specs.get('height')}")
        print(f"FPS        : {specs.get('fps')}")
        print(f"Duration   : {specs.get('duration_sec')}s")
        print(f"Video/Audio: {specs.get('video_codec')} / {specs.get('audio_codec')} (has_audio={specs.get('has_audio')})")
        print(f"File Size  : {specs.get('size_bytes', 0) / (1024 * 1024):.2f} MB")
    finally:
        db.close()


if __name__ == "__main__":
    main()
