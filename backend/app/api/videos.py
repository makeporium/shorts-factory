import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core.config import AUDIO_DIR, RENDERS_DIR, EXPORTS_DIR, ensure_directories
from app.models.entities import (
    Video,
    Script,
    Scene,
    VoiceProfile,
    CaptionConfiguration,
    VideoMetadata,
    RenderingTask,
    Approval,
    StockAsset,
    AssetUsage,
)
from app.services.voice.tts import generate_voiceover, normalize_audio_to_wav, probe_media_duration
from app.services.captions.engine import build_phrase_cues, save_captions_bundle
from app.services.rendering.ffmpeg_renderer import render_short_video
from app.services.seo.generator import generate_seo_metadata
from app.services.quality.checker import run_quality_checks

router = APIRouter(prefix="/api/videos", tags=["videos"])


class VideoCreate(BaseModel):
    script_id: int
    editing_style: Optional[str] = None
    caption_style: Optional[str] = None


class VoiceGenRequest(BaseModel):
    voice_profile_id: Optional[int] = None
    speed: float = 1.0


class ApprovalRequest(BaseModel):
    decision: str  # approved | rejected | changes_requested
    note: str = ""


def _serialize_video(v: Video, db: Session) -> Dict[str, Any]:
    meta = v.metadata_record
    scenes = v.script.scenes if v.script else []
    asset_licenses = []
    for sc in scenes:
        if sc.selected_asset:
            a = sc.selected_asset
            asset_licenses.append({
                "scene_number": sc.scene_number,
                "asset_id": a.id,
                "title": a.title,
                "source_platform": a.source_platform,
                "source_url": a.source_url,
                "creator": a.creator,
                "license_name": a.license_name,
                "attribution_required": a.attribution_required,
            })

    return {
        "id": v.id,
        "title": v.title,
        "channel_id": v.channel_id,
        "channel_name": v.channel.name if v.channel else None,
        "channel_accent": v.channel.accent_color if v.channel else "#F59E0B",
        "topic_id": v.topic_id,
        "topic_title": v.topic.title if v.topic else None,
        "script_id": v.script_id,
        "editing_style": v.editing_style,
        "caption_style": v.caption_style,
        "status": v.status,
        "duration_sec": v.duration_sec,
        "width": v.width,
        "height": v.height,
        "fps": v.fps,
        "voiceover_url": f"/api/media/audio/{Path(v.voiceover_path).name}" if v.voiceover_path else None,
        "output_url": f"/api/media/renders/{Path(v.output_path).name}" if v.output_path else None,
        "output_path": v.output_path,
        "captions_path": v.captions_path,
        "error_message": v.error_message,
        "metadata": {
            "title_options": meta.title_options,
            "recommended_title": meta.recommended_title,
            "description": meta.description,
            "hashtags": meta.hashtags,
            "search_keywords": meta.search_keywords,
            "category": meta.category,
            "pinned_comment": meta.pinned_comment,
            "cover_text": meta.cover_text,
        }
        if meta
        else None,
        "asset_licenses": asset_licenses,
        "updated_at": v.updated_at.isoformat() if v.updated_at else None,
    }


@router.get("")
def list_videos(db: Session = Depends(get_db)):
    rows = db.query(Video).order_by(Video.updated_at.desc()).all()
    return [_serialize_video(v, db) for v in rows]


@router.get("/{video_id}")
def get_video(video_id: int, db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Video not found")
    return _serialize_video(v, db)


@router.post("", status_code=201)
def create_video_project(payload: VideoCreate, db: Session = Depends(get_db)):
    script = db.query(Script).filter(Script.id == payload.script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    channel = script.topic.channel if script.topic else None
    v = Video(
        channel_id=channel.id if channel else None,
        topic_id=script.topic_id,
        script_id=script.id,
        title=script.topic.title if script.topic else f"Short #{script.id}",
        editing_style=payload.editing_style or (channel.editing_style if channel else "cinematic_documentary"),
        caption_style=payload.caption_style or (channel.caption_style if channel else "clean_documentary"),
        status="draft",
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return _serialize_video(v, db)


@router.post("/{video_id}/generate-voice")
def generate_video_voice(video_id: int, payload: VoiceGenRequest, db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id).first()
    if not v or not v.script:
        raise HTTPException(status_code=404, detail="Video or attached script not found")

    vp = None
    if payload.voice_profile_id:
        vp = db.query(VoiceProfile).filter(VoiceProfile.id == payload.voice_profile_id).first()
    if not vp:
        vp = db.query(VoiceProfile).filter_by(provider="edge_tts").first()
    if not vp:
        raise HTTPException(status_code=400, detail="No TTS voice profile configured.")

    base = f"video_{v.id}_{uuid.uuid4().hex[:6]}"
    try:
        result = generate_voiceover(
            text=v.script.full_text,
            output_dir=AUDIO_DIR,
            base_name=base,
            provider=vp.provider,
            voice_id=vp.voice_id,
            speed=payload.speed or vp.speed or 1.0,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Automatically build synchronized captions from real word boundaries
    cap_cfg = db.query(CaptionConfiguration).filter_by(style_key=v.caption_style).first()
    style_dict = {
        "font_family": cap_cfg.font_family,
        "font_size": cap_cfg.font_size,
        "primary_color": cap_cfg.primary_color,
        "highlight_color": cap_cfg.highlight_color,
        "outline_color": cap_cfg.outline_color,
        "outline_width": cap_cfg.outline_width,
        "background_box": cap_cfg.background_box,
        "safe_margin_bottom": cap_cfg.safe_margin_bottom,
        "animation": cap_cfg.animation,
    } if cap_cfg else {}

    cues = build_phrase_cues(
        timings=result["timings"],
        fallback_text=v.script.full_text,
        total_duration_sec=result["duration_sec"],
        words_per_cue=4,
    )
    bundle = save_captions_bundle(cues, AUDIO_DIR, base, style_config=style_dict)

    v.voiceover_path = result["audio_path"]
    v.captions_path = bundle["ass_path"]
    v.duration_sec = result["duration_sec"]
    db.commit()
    db.refresh(v)

    return {
        "video": _serialize_video(v, db),
        "voice": {
            "provider": result["provider"],
            "voice_id": result["voice_id"],
            "duration_sec": result["duration_sec"],
            "word_timestamps": result["word_count"],
        },
        "captions_count": len(cues),
    }


@router.post("/{video_id}/upload-voice")
async def upload_manual_voice(video_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id).first()
    if not v or not v.script:
        raise HTTPException(status_code=404, detail="Video or script not found")

    ensure_directories()
    base = f"video_{v.id}_manual_{uuid.uuid4().hex[:6]}"
    ext = Path(file.filename or "voice.wav").suffix.lower() or ".wav"
    raw_path = AUDIO_DIR / f"{base}_raw{ext}"
    norm_wav = AUDIO_DIR / f"{base}.wav"
    raw_path.write_bytes(await file.read())
    normalize_audio_to_wav(raw_path, norm_wav)
    raw_path.unlink(missing_ok=True)

    dur = probe_media_duration(norm_wav) or 0.0
    cues = build_phrase_cues([], fallback_text=v.script.full_text, total_duration_sec=dur, words_per_cue=4)
    bundle = save_captions_bundle(cues, AUDIO_DIR, base)

    v.voiceover_path = str(norm_wav)
    v.captions_path = bundle["ass_path"]
    v.duration_sec = dur
    db.commit()
    db.refresh(v)
    return _serialize_video(v, db)


@router.post("/{video_id}/generate-seo")
def generate_video_seo(video_id: int, db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id).first()
    if not v or not v.script:
        raise HTTPException(status_code=404, detail="Video or script not found")

    seo = generate_seo_metadata(
        topic_title=v.title,
        script_text=v.script.full_text,
        channel_name=v.channel.name if v.channel else "Shorts Factory",
        channel_seo=v.channel.seo_preferences if v.channel else {},
    )
    meta = v.metadata_record
    if meta:
        for k, val in seo.items():
            setattr(meta, k, val)
    else:
        db.add(VideoMetadata(video_id=v.id, **seo))
    db.commit()
    db.refresh(v)
    return _serialize_video(v, db)


@router.post("/{video_id}/render")
def render_video(video_id: int, db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id).first()
    if not v or not v.script:
        raise HTTPException(status_code=404, detail="Video or script not found")
    if not v.voiceover_path or not Path(v.voiceover_path).exists():
        raise HTTPException(status_code=400, detail="Generate or upload a voiceover before rendering.")

    scenes = v.script.scenes
    if not scenes:
        raise HTTPException(status_code=400, detail="Plan scenes in Script Studio before rendering.")

    missing = [sc.scene_number for sc in scenes if not sc.selected_asset or not Path(sc.selected_asset.file_path).exists()]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Missing visual assets on scene(s): {missing}. Assign stock footage or generate editorial cards first.",
        )

    # Scale scene durations proportionally so total matches actual narration audio duration
    audio_dur = probe_media_duration(Path(v.voiceover_path)) or v.duration_sec or 45.0
    est_total = sum(max(1.5, float(sc.estimated_duration_sec)) for sc in scenes) or 1.0
    scale_factor = audio_dur / est_total

    render_scenes = []
    for sc in scenes:
        render_scenes.append({
            "asset_path": sc.selected_asset.file_path,
            "media_type": sc.selected_asset.media_type,
            "duration_sec": max(1.5, float(sc.estimated_duration_sec) * scale_factor),
            "transition_type": sc.transition_type,
        })

    task = RenderingTask(
        video_id=v.id,
        status="running",
        started_at=datetime.now(timezone.utc),
    )
    v.status = "rendering"
    v.error_message = None
    db.add(task)
    db.commit()

    out_mp4 = RENDERS_DIR / f"short_{v.id}_{uuid.uuid4().hex[:6]}.mp4"
    ass_path = Path(v.captions_path) if v.captions_path and Path(v.captions_path).exists() else None
    music_path = Path(v.music_path) if v.music_path and Path(v.music_path).exists() else None

    try:
        result = render_short_video(
            scenes=render_scenes,
            audio_path=Path(v.voiceover_path),
            captions_ass_path=ass_path,
            output_mp4=out_mp4,
            music_path=music_path,
        )
        specs = result["specs"]
        v.output_path = str(out_mp4)
        v.duration_sec = specs.get("duration_sec") or audio_dur
        v.width = specs.get("width") or 1080
        v.height = specs.get("height") or 1920
        v.fps = int(round(specs.get("fps") or 30))
        v.status = "awaiting_approval"

        task.status = "completed"
        task.progress = 100.0
        task.ffmpeg_command = result["command"]
        task.finished_at = datetime.now(timezone.utc)

        # Track asset usage history
        for sc in scenes:
            db.add(AssetUsage(asset_id=sc.selected_asset_id, video_id=v.id, scene_id=sc.id))

        # Auto-generate SEO metadata if missing
        if not v.metadata_record:
            seo = generate_seo_metadata(
                topic_title=v.title,
                script_text=v.script.full_text,
                channel_name=v.channel.name if v.channel else "Shorts Factory",
                channel_seo=v.channel.seo_preferences if v.channel else {},
            )
            db.add(VideoMetadata(video_id=v.id, **seo))

        db.commit()
        db.refresh(v)
        return {"video": _serialize_video(v, db), "specs": specs}
    except Exception as e:
        v.status = "failed"
        v.error_message = str(e)
        task.status = "failed"
        task.error_message = str(e)
        task.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{video_id}/qc")
def get_video_qc(video_id: int, db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Video not found")
    return run_quality_checks(v)


@router.post("/{video_id}/approval")
def decide_approval(video_id: int, payload: ApprovalRequest, db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Video not found")
    if payload.decision not in ("approved", "rejected", "changes_requested"):
        raise HTTPException(status_code=400, detail="Invalid decision")

    qc = run_quality_checks(v)
    if payload.decision == "approved" and not qc["passed"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve video with blocking QC errors: {'; '.join(qc['errors'])}",
        )

    db.add(
        Approval(
            video_id=v.id,
            decision=payload.decision,
            reviewer_note=payload.note,
            quality_errors=qc["errors"],
            quality_warnings=qc["warnings"],
        )
    )
    v.status = "approved" if payload.decision == "approved" else ("rejected" if payload.decision == "rejected" else "draft")
    db.commit()
    db.refresh(v)
    return _serialize_video(v, db)


@router.post("/{video_id}/export")
def export_video_bundle(video_id: int, db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id).first()
    if not v or not v.output_path or not Path(v.output_path).exists():
        raise HTTPException(status_code=404, detail="Rendered MP4 not found.")

    ensure_directories()
    export_dir = EXPORTS_DIR / f"video_{v.id}"
    export_dir.mkdir(parents=True, exist_ok=True)
    mp4_dest = export_dir / f"short_{v.id}.mp4"
    mp4_dest.write_bytes(Path(v.output_path).read_bytes())

    meta = v.metadata_record
    meta_dict = {
        "video_id": v.id,
        "title": v.title,
        "recommended_title": meta.recommended_title if meta else v.title,
        "title_options": meta.title_options if meta else [v.title],
        "description": meta.description if meta else "",
        "hashtags": meta.hashtags if meta else [],
        "search_keywords": meta.search_keywords if meta else [],
        "category": meta.category if meta else "Education",
        "pinned_comment": meta.pinned_comment if meta else "",
        "cover_text": meta.cover_text if meta else "",
        "duration_sec": v.duration_sec,
        "resolution": f"{v.width}x{v.height}",
    }
    json_dest = export_dir / f"short_{v.id}_metadata.json"
    json_dest.write_text(json.dumps(meta_dict, indent=2), encoding="utf-8")

    txt_dest = export_dir / f"short_{v.id}_youtube.txt"
    txt_dest.write_text(
        f"TITLE:\n{meta_dict['recommended_title']}\n\n"
        f"DESCRIPTION:\n{meta_dict['description']}\n\n"
        f"HASHTAGS:\n{' '.join(meta_dict['hashtags'])}\n\n"
        f"PINNED COMMENT:\n{meta_dict['pinned_comment']}\n",
        encoding="utf-8",
    )
    v.status = "exported"
    db.commit()
    return {
        "exported": True,
        "export_dir": str(export_dir),
        "files": [str(mp4_dest), str(json_dest), str(txt_dest)],
    }
