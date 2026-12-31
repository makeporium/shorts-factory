import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any
from app.database.session import SessionLocal
from app.models.entities import (
    ProductionBatch,
    ProductionJob,
    Topic,
    Script,
    Video,
    VideoMetadata,
    VoiceProfile,
    CaptionConfiguration,
)
from app.core.config import AUDIO_DIR, RENDERS_DIR
from app.services.scripting.planner import (
    assemble_full_text,
    estimate_words_and_duration,
    plan_scenes_from_script,
)
from app.services.voice.tts import generate_voiceover, probe_media_duration
from app.services.captions.engine import build_phrase_cues, save_captions_bundle
from app.services.rendering.ffmpeg_renderer import render_short_video
from app.services.seo.generator import generate_seo_metadata
from app.api.assets import generate_scene_card

_ACTIVE_BATCHES: Dict[int, threading.Event] = {}
_LOCK = threading.Lock()

STAGES = ["research", "script", "scene_plan", "footage", "voice", "captions", "render", "seo"]


def _set_stage(db, job: ProductionJob, stage: str, state: str, progress: float):
    states = dict(job.stage_states or {s: "pending" for s in STAGES})
    states[stage] = state
    job.stage_states = states
    job.current_stage = stage
    job.progress = progress
    job.updated_at = datetime.now(timezone.utc)
    db.commit()


def _run_single_job(batch_id: int, job_id: int, stop_event: threading.Event) -> None:
    db = SessionLocal()
    try:
        batch = db.query(ProductionBatch).filter(ProductionBatch.id == batch_id).first()
        job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
        if not batch or not job:
            return
        if stop_event.is_set():
            job.status = "paused"
            db.commit()
            return

        topic = db.query(Topic).filter(Topic.id == job.topic_id).first()
        if not topic:
            job.status = "failed"
            job.error_message = "Topic not found."
            db.commit()
            return

        job.status = "running"
        job.error_message = None
        db.commit()

        # 1. Research check
        _set_stage(db, job, "research", "done", 10.0)

        # 2. Script (reuse existing approved/draft script if available)
        script = db.query(Script).filter(Script.topic_id == topic.id).order_by(Script.version.desc()).first()
        if not script:
            raise RuntimeError(
                "No script exists for this topic yet. Add or paste a script in Script Studio first (zero-budget mode avoids inventing facts)."
            )
        _set_stage(db, job, "script", "done", 25.0)

        if stop_event.is_set():
            job.status = "paused"
            db.commit()
            return

        # 3. Scene planning
        if not script.scenes:
            ch = topic.channel
            plan = plan_scenes_from_script(
                sections={
                    "hook": script.hook,
                    "introduction": script.introduction,
                    "main_explanation": script.main_explanation,
                    "supporting_facts": script.supporting_facts,
                    "conclusion": script.conclusion,
                    "cta": script.cta,
                },
                topic_title=topic.title,
                editing_style=batch.editing_style or (ch.editing_style if ch else "cinematic_documentary"),
                channel_category=ch.category if ch else "documentary",
            )
            from app.models.entities import Scene
            for p in plan.scenes:
                db.add(Scene(
                    script_id=script.id,
                    scene_number=p.scene_number,
                    narration_text=p.narration_text,
                    visual_description=p.visual_description,
                    search_keywords=p.search_keywords,
                    footage_category=p.footage_category,
                    estimated_duration_sec=p.estimated_duration_sec,
                    transition_type=p.transition_type,
                    caption_text=p.caption_text,
                    graphics_instructions=p.graphics_instructions,
                ))
            db.commit()
            db.refresh(script)
        _set_stage(db, job, "scene_plan", "done", 40.0)

        # 4. Footage / editorial card fallback for any unassigned scene
        for sc in script.scenes:
            if not sc.selected_asset_id or not sc.selected_asset:
                generate_scene_card(sc.id, db)
        db.refresh(script)
        _set_stage(db, job, "footage", "done", 55.0)

        if stop_event.is_set():
            job.status = "paused"
            db.commit()
            return

        # Create/attach video project
        video = db.query(Video).filter(Video.id == job.video_id).first() if job.video_id else None
        if not video:
            video = Video(
                channel_id=batch.channel_id or topic.channel_id,
                topic_id=topic.id,
                script_id=script.id,
                title=topic.title,
                editing_style=batch.editing_style,
                caption_style=batch.caption_style,
                status="rendering",
            )
            db.add(video)
            db.commit()
            db.refresh(video)
            job.video_id = video.id
            db.commit()

        # 5. Voiceover generation
        vp = db.query(VoiceProfile).filter(VoiceProfile.id == batch.voice_profile_id).first() if batch.voice_profile_id else None
        base = f"batch_{batch.id}_job_{job.id}_{uuid.uuid4().hex[:4]}"
        voice_res = generate_voiceover(
            text=script.full_text,
            output_dir=AUDIO_DIR,
            base_name=base,
            provider=vp.provider if vp and vp.provider in ("piper", "edge_tts", "windows_sapi") else "windows_sapi",
            voice_id=vp.voice_id if vp and vp.voice_id else "Microsoft David Desktop",
            speed=vp.speed if vp else 1.0,
        )
        video.voiceover_path = voice_res["audio_path"]
        _set_stage(db, job, "voice", "done", 70.0)

        # 6. Captions
        cap_cfg = db.query(CaptionConfiguration).filter_by(style_key=batch.caption_style).first()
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
        cues = build_phrase_cues(voice_res["timings"], script.full_text, voice_res["duration_sec"], words_per_cue=4)
        bundle = save_captions_bundle(cues, AUDIO_DIR, base, style_config=style_dict)
        video.captions_path = bundle["ass_path"]
        _set_stage(db, job, "captions", "done", 80.0)

        # 7. Render 1080x1920 MP4
        audio_dur = probe_media_duration(Path(video.voiceover_path)) or voice_res["duration_sec"] or 45.0
        est_total = sum(max(1.5, float(sc.estimated_duration_sec)) for sc in script.scenes) or 1.0
        scale = audio_dur / est_total
        render_scenes = [
            {
                "asset_path": sc.selected_asset.file_path,
                "media_type": sc.selected_asset.media_type,
                "duration_sec": max(1.5, float(sc.estimated_duration_sec) * scale),
                "transition_type": sc.transition_type,
            }
            for sc in script.scenes
        ]
        out_mp4 = RENDERS_DIR / f"short_v{video.id}_{uuid.uuid4().hex[:5]}.mp4"
        res = render_short_video(
            scenes=render_scenes,
            audio_path=Path(video.voiceover_path),
            captions_ass_path=Path(video.captions_path),
            output_mp4=out_mp4,
        )
        specs = res["specs"]
        video.output_path = str(out_mp4)
        video.duration_sec = specs.get("duration_sec") or audio_dur
        video.width = specs.get("width") or 1080
        video.height = specs.get("height") or 1920
        video.fps = int(round(specs.get("fps") or 30))
        video.status = "awaiting_approval"
        _set_stage(db, job, "render", "done", 92.0)

        # 8. SEO
        if not video.metadata_record:
            seo = generate_seo_metadata(
                topic_title=topic.title,
                script_text=script.full_text,
                channel_name=topic.channel.name if topic.channel else "Shorts Factory",
                channel_seo=topic.channel.seo_preferences if topic.channel else {},
            )
            db.add(VideoMetadata(video_id=video.id, **seo))
        _set_stage(db, job, "seo", "done", 100.0)
        job.status = "completed"
        db.commit()
    except Exception as exc:
        job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            states = dict(job.stage_states or {})
            states[job.current_stage] = "failed"
            job.stage_states = states
            db.commit()
    finally:
        db.close()


def _run_batch_thread(batch_id: int, stop_event: threading.Event) -> None:
    db = SessionLocal()
    try:
        batch = db.query(ProductionBatch).filter(ProductionBatch.id == batch_id).first()
        if not batch:
            return
        batch.status = "running"
        db.commit()
        max_workers = max(1, min(4, int(batch.max_concurrency or 1)))
        job_ids = [j.id for j in batch.jobs if j.status in ("queued", "paused")]
    finally:
        db.close()

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(_run_single_job, batch_id, jid, stop_event) for jid in job_ids]
        for f in futures:
            f.result()

    db = SessionLocal()
    try:
        batch = db.query(ProductionBatch).filter(ProductionBatch.id == batch_id).first()
        if batch:
            statuses = {j.status for j in batch.jobs}
            if stop_event.is_set() and ("queued" in statuses or "paused" in statuses):
                batch.status = "paused"
            elif "failed" in statuses and "completed" in statuses:
                batch.status = "completed_with_errors"
            elif "failed" in statuses:
                batch.status = "completed_with_errors"
            else:
                batch.status = "completed"
            db.commit()
    finally:
        db.close()
        with _LOCK:
            _ACTIVE_BATCHES.pop(batch_id, None)


def start_batch(batch_id: int) -> bool:
    with _LOCK:
        if batch_id in _ACTIVE_BATCHES:
            return False
        stop_event = threading.Event()
        _ACTIVE_BATCHES[batch_id] = stop_event
    t = threading.Thread(target=_run_batch_thread, args=(batch_id, stop_event), daemon=True)
    t.start()
    return True


def pause_batch(batch_id: int) -> bool:
    with _LOCK:
        ev = _ACTIVE_BATCHES.get(batch_id)
        if ev:
            ev.set()
            return True
    return False
