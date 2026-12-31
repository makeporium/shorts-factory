from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.session import get_db
from app.models.entities import Channel, Topic, Video
from app.schemas.common import ChannelOut, ChannelUpdate

router = APIRouter(prefix="/api/channels", tags=["channels"])


def _enrich_channel(ch: Channel, db: Session) -> ChannelOut:
    out = ChannelOut.model_validate(ch)
    out.topics_count = db.query(func.count(Topic.id)).filter(Topic.channel_id == ch.id).scalar() or 0
    out.videos_produced = db.query(func.count(Video.id)).filter(Video.channel_id == ch.id).scalar() or 0
    out.videos_approved = (
        db.query(func.count(Video.id))
        .filter(Video.channel_id == ch.id, Video.status.in_(["approved", "exported"]))
        .scalar()
        or 0
    )
    out.videos_pending = (
        db.query(func.count(Video.id))
        .filter(Video.channel_id == ch.id, Video.status.in_(["draft", "rendering", "awaiting_approval"]))
        .scalar()
        or 0
    )
    return out


@router.get("", response_model=List[ChannelOut])
def list_channels(db: Session = Depends(get_db)):
    channels = db.query(Channel).order_by(Channel.id.asc()).all()
    return [_enrich_channel(ch, db) for ch in channels]


@router.get("/{channel_id}", response_model=ChannelOut)
def get_channel(channel_id: int, db: Session = Depends(get_db)):
    ch = db.query(Channel).filter(Channel.id == channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")
    return _enrich_channel(ch, db)


@router.patch("/{channel_id}", response_model=ChannelOut)
def update_channel(channel_id: int, payload: ChannelUpdate, db: Session = Depends(get_db)):
    ch = db.query(Channel).filter(Channel.id == channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(ch, field, value)

    db.commit()
    db.refresh(ch)
    return _enrich_channel(ch, db)


@router.post("/{channel_id}/toggle", response_model=ChannelOut)
def toggle_channel(channel_id: int, db: Session = Depends(get_db)):
    ch = db.query(Channel).filter(Channel.id == channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")
    ch.is_enabled = not ch.is_enabled
    db.commit()
    db.refresh(ch)
    return _enrich_channel(ch, db)
