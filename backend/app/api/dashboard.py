from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.session import get_db
from app.models.entities import (
    Channel,
    Topic,
    Video,
    ProductionBatch,
    ProductionJob,
    ApplicationSettings,
    StockAsset,
    Script,
)
from app.core.tools import get_environment_status

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "Shorts Factory API",
        "environment": get_environment_status(),
    }


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    total_channels = db.query(func.count(Channel.id)).scalar() or 0
    enabled_channels = db.query(func.count(Channel.id)).filter(Channel.is_enabled.is_(True)).scalar() or 0
    total_topics = db.query(func.count(Topic.id)).scalar() or 0
    pending_topics = db.query(func.count(Topic.id)).filter(Topic.status == "pending").scalar() or 0
    total_scripts = db.query(func.count(Script.id)).scalar() or 0
    total_assets = db.query(func.count(StockAsset.id)).scalar() or 0

    total_videos = db.query(func.count(Video.id)).scalar() or 0
    awaiting_approval = db.query(func.count(Video.id)).filter(Video.status == "awaiting_approval").scalar() or 0
    approved_videos = db.query(func.count(Video.id)).filter(Video.status.in_(["approved", "exported"])).scalar() or 0
    rejected_videos = db.query(func.count(Video.id)).filter(Video.status == "rejected").scalar() or 0
    rendering_videos = db.query(func.count(Video.id)).filter(Video.status == "rendering").scalar() or 0
    failed_videos = db.query(func.count(Video.id)).filter(Video.status == "failed").scalar() or 0
    failed_jobs = db.query(func.count(ProductionJob.id)).filter(ProductionJob.status == "failed").scalar() or 0
    total_batches = db.query(func.count(ProductionBatch.id)).scalar() or 0

    target_setting = db.query(ApplicationSettings).filter_by(key="monthly_production_target").first()
    monthly_target = int(target_setting.value) if target_setting and target_setting.value else 60

    # Channel breakdown from real DB rows
    channels = db.query(Channel).order_by(Channel.id.asc()).all()
    channel_summaries = []
    for ch in channels:
        t_count = db.query(func.count(Topic.id)).filter(Topic.channel_id == ch.id).scalar() or 0
        v_count = db.query(func.count(Video.id)).filter(Video.channel_id == ch.id).scalar() or 0
        v_approved = (
            db.query(func.count(Video.id))
            .filter(Video.channel_id == ch.id, Video.status.in_(["approved", "exported"]))
            .scalar()
            or 0
        )
        v_pending = (
            db.query(func.count(Video.id))
            .filter(Video.channel_id == ch.id, Video.status.in_(["draft", "rendering", "awaiting_approval"]))
            .scalar()
            or 0
        )
        channel_summaries.append({
            "id": ch.id,
            "name": ch.name,
            "slug": ch.slug,
            "category": ch.category,
            "accent_color": ch.accent_color,
            "editing_style": ch.editing_style,
            "weekly_target": ch.weekly_target,
            "is_enabled": ch.is_enabled,
            "topics_count": t_count,
            "videos_produced": v_count,
            "videos_approved": v_approved,
            "videos_pending": v_pending,
        })

    # Recent activity assembled strictly from real DB records
    activity = []
    recent_topics = db.query(Topic).order_by(Topic.updated_at.desc()).limit(6).all()
    for t in recent_topics:
        activity.append({
            "type": "topic",
            "id": t.id,
            "title": t.title,
            "subtitle": f"{t.channel.name if t.channel else 'Channel'} • Status: {t.status}",
            "status": t.status,
            "timestamp": t.updated_at.isoformat() if t.updated_at else None,
        })
    recent_videos = db.query(Video).order_by(Video.updated_at.desc()).limit(6).all()
    for v in recent_videos:
        activity.append({
            "type": "video",
            "id": v.id,
            "title": v.title,
            "subtitle": f"{v.channel.name if v.channel else 'Channel'} • Video: {v.status}",
            "status": v.status,
            "timestamp": v.updated_at.isoformat() if v.updated_at else None,
        })
    recent_batches = db.query(ProductionBatch).order_by(ProductionBatch.updated_at.desc()).limit(4).all()
    for b in recent_batches:
        activity.append({
            "type": "batch",
            "id": b.id,
            "title": b.name,
            "subtitle": f"Batch • {b.status}",
            "status": b.status,
            "timestamp": b.updated_at.isoformat() if b.updated_at else None,
        })

    activity.sort(key=lambda x: x["timestamp"] or "", reverse=True)

    return {
        "metrics": {
            "total_channels": total_channels,
            "enabled_channels": enabled_channels,
            "total_topics": total_topics,
            "pending_topics": pending_topics,
            "total_scripts": total_scripts,
            "total_assets": total_assets,
            "total_videos": total_videos,
            "awaiting_approval": awaiting_approval,
            "approved_videos": approved_videos,
            "rejected_videos": rejected_videos,
            "rendering_videos": rendering_videos,
            "failed_jobs": failed_jobs + failed_videos,
            "total_batches": total_batches,
            "monthly_production_target": monthly_target,
        },
        "channels": channel_summaries,
        "recent_activity": activity[:10],
        "environment": get_environment_status(),
    }
