from pathlib import Path
from typing import Dict, Any, List
from collections import Counter
from app.models.entities import Video
from app.services.voice.tts import probe_video_specs


def run_quality_checks(video: Video, min_duration: float = 25.0, max_duration: float = 60.0) -> Dict[str, Any]:
    """
    Validate a rendered Short before approval.
    Returns blocking errors separately from non-blocking warnings.
    """
    errors: List[str] = []
    warnings: List[str] = []
    specs: Dict[str, Any] = {}

    if not video.output_path:
        errors.append("No rendered MP4 attached to this video.")
        return {"passed": False, "errors": errors, "warnings": warnings, "specs": specs}

    mp4 = Path(video.output_path)
    if not mp4.exists() or mp4.stat().st_size == 0:
        errors.append(f"Rendered file missing or empty: {mp4.name}")
        return {"passed": False, "errors": errors, "warnings": warnings, "specs": specs}

    specs = probe_video_specs(mp4)
    w = specs.get("width")
    h = specs.get("height")
    dur = specs.get("duration_sec")

    # Resolution & aspect ratio
    if w != 1080 or h != 1920:
        errors.append(f"Expected 1080x1920 (9:16), got {w}x{h}.")

    # Duration bounds
    if dur is None:
        errors.append("Could not read video duration from MP4.")
    elif dur < min_duration:
        errors.append(f"Duration {dur:.1f}s is below minimum {min_duration:.0f}s.")
    elif dur > max_duration:
        errors.append(f"Duration {dur:.1f}s exceeds maximum {max_duration:.0f}s.")
    elif dur > max_duration - 3 or dur < min_duration + 2:
        warnings.append(f"Duration ({dur:.1f}s) is close to Shorts bounds ({min_duration:.0f}–{max_duration:.0f}s).")

    # Audio & narration
    if not specs.get("has_audio"):
        errors.append("Rendered MP4 has no audio track.")
    if not video.voiceover_path or not Path(video.voiceover_path).exists():
        errors.append("Source narration audio file is missing.")

    # Captions
    if not video.captions_path or not Path(video.captions_path).exists():
        warnings.append("Synchronized captions file is missing.")

    # Scene assets & licences
    scenes = video.script.scenes if video.script else []
    if not scenes:
        errors.append("Video has no planned scenes.")
    else:
        asset_ids: List[int] = []
        for sc in scenes:
            if not sc.selected_asset or not Path(sc.selected_asset.file_path).exists():
                errors.append(f"Scene {sc.scene_number} is missing a valid visual asset.")
                continue
            a = sc.selected_asset
            asset_ids.append(a.id)
            if not (a.license_name or "").strip():
                warnings.append(f"Scene {sc.scene_number} asset '{a.title}' has no licence name recorded.")
            if not (a.source_url or "").strip():
                warnings.append(f"Scene {sc.scene_number} asset '{a.title}' has no source URL recorded.")
            if a.attribution_required:
                warnings.append(f"Scene {sc.scene_number} requires attribution for '{a.creator or a.title}'.")

        counts = Counter(asset_ids)
        for aid, cnt in counts.items():
            if cnt > 1:
                warnings.append(f"Asset #{aid} is reused {cnt} times in this video.")

    # Video codec check
    if specs.get("video_codec") and specs["video_codec"].lower() not in ("h264", "avc1"):
        warnings.append(f"Video codec is '{specs['video_codec']}' (H.264 recommended for YouTube).")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "specs": specs,
    }
