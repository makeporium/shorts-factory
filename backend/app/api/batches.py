from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import ProductionBatch, ProductionJob, Topic, Channel
from app.services.workers.batch_runner import start_batch, pause_batch, STAGES

router = APIRouter(prefix="/api/batches", tags=["batches"])


class BatchCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    channel_id: int
    topic_ids: List[int] = Field(min_length=1)
    target_duration_sec: int = Field(default=45, ge=25, le=60)
    voice_profile_id: Optional[int] = None
    caption_style: str = "clean_documentary"
    editing_style: str = "cinematic_documentary"
    max_concurrency: int = Field(default=1, ge=1, le=4)
    auto_start: bool = True


def _serialize_batch(b: ProductionBatch) -> Dict[str, Any]:
    return {
        "id": b.id,
        "name": b.name,
        "channel_id": b.channel_id,
        "channel_name": b.channel.name if b.channel else None,
        "target_duration_sec": b.target_duration_sec,
        "caption_style": b.caption_style,
        "editing_style": b.editing_style,
        "max_concurrency": b.max_concurrency,
        "status": b.status,
        "created_at": b.created_at.isoformat() if b.created_at else None,
        "jobs": [
            {
                "id": j.id,
                "topic_id": j.topic_id,
                "topic_title": j.topic.title if j.topic else None,
                "video_id": j.video_id,
                "status": j.status,
                "current_stage": j.current_stage,
                "stage_states": j.stage_states or {},
                "progress": j.progress,
                "retry_count": j.retry_count,
                "error_message": j.error_message,
            }
            for j in b.jobs
        ],
    }


@router.get("")
def list_batches(db: Session = Depends(get_db)):
    rows = db.query(ProductionBatch).order_by(ProductionBatch.created_at.desc()).all()
    return [_serialize_batch(b) for b in rows]


@router.post("", status_code=201)
def create_batch(payload: BatchCreate, db: Session = Depends(get_db)):
    ch = db.query(Channel).filter(Channel.id == payload.channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")

    topics = db.query(Topic).filter(Topic.id.in_(payload.topic_ids)).all()
    if not topics:
        raise HTTPException(status_code=400, detail="No valid topics selected.")

    batch = ProductionBatch(
        name=payload.name.strip(),
        channel_id=ch.id,
        target_duration_sec=payload.target_duration_sec,
        voice_profile_id=payload.voice_profile_id or ch.voice_profile_id,
        caption_style=payload.caption_style or ch.caption_style,
        editing_style=payload.editing_style or ch.editing_style,
        max_concurrency=payload.max_concurrency,
        status="pending",
    )
    db.add(batch)
    db.flush()

    for t in topics:
        db.add(
            ProductionJob(
                batch_id=batch.id,
                topic_id=t.id,
                status="queued",
                current_stage="research",
                stage_states={s: "pending" for s in STAGES},
                progress=0.0,
            )
        )
    db.commit()
    db.refresh(batch)

    if payload.auto_start:
        start_batch(batch.id)
        db.refresh(batch)
    return _serialize_batch(batch)


@router.post("/{batch_id}/pause")
def pause_batch_route(batch_id: int, db: Session = Depends(get_db)):
    batch = db.query(ProductionBatch).filter(ProductionBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    pause_batch(batch_id)
    batch.status = "paused"
    db.commit()
    db.refresh(batch)
    return _serialize_batch(batch)


@router.post("/{batch_id}/resume")
def resume_batch_route(batch_id: int, db: Session = Depends(get_db)):
    batch = db.query(ProductionBatch).filter(ProductionBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    start_batch(batch_id)
    db.refresh(batch)
    return _serialize_batch(batch)


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = "queued"
    job.error_message = None
    job.retry_count = (job.retry_count or 0) + 1
    job.progress = 0.0
    job.stage_states = {s: "pending" for s in STAGES}
    db.commit()
    start_batch(job.batch_id)
    return {"retried": True, "job_id": job.id, "batch_id": job.batch_id}
