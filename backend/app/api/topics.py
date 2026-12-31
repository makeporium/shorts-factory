import csv
import io
import re
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database.session import get_db
from app.models.entities import Topic, Channel
from app.schemas.common import TopicCreate, TopicBulkCreate, TopicUpdate, TopicOut

router = APIRouter(prefix="/api/topics", tags=["topics"])

VALID_STATUSES = {"pending", "researched", "scripted", "completed", "rejected"}


def normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.strip().lower())


def _to_out(t: Topic) -> TopicOut:
    return TopicOut(
        id=t.id,
        channel_id=t.channel_id,
        channel_name=t.channel.name if t.channel else None,
        channel_accent=t.channel.accent_color if t.channel else None,
        title=t.title,
        description=t.description or "",
        research_notes=t.research_notes or "",
        status=t.status,
        priority=t.priority,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


@router.get("", response_model=List[TopicOut])
def list_topics(
    channel_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Topic)
    if channel_id is not None:
        q = q.filter(Topic.channel_id == channel_id)
    if status and status != "all":
        q = q.filter(Topic.status == status)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        q = q.filter(Topic.title.ilike(pattern) | Topic.description.ilike(pattern))
    topics = q.order_by(Topic.updated_at.desc()).all()
    return [_to_out(t) for t in topics]


@router.post("", response_model=TopicOut, status_code=201)
def create_topic(payload: TopicCreate, db: Session = Depends(get_db)):
    ch = db.query(Channel).filter(Channel.id == payload.channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Selected channel does not exist")
    if payload.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {sorted(VALID_STATUSES)}")

    norm = normalize_title(payload.title)
    existing = db.query(Topic).filter_by(channel_id=payload.channel_id, normalized_title=norm).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate topic: '{payload.title.strip()}' already exists in {ch.name}.",
        )

    topic = Topic(
        channel_id=payload.channel_id,
        title=payload.title.strip(),
        normalized_title=norm,
        description=payload.description.strip(),
        research_notes=payload.research_notes.strip(),
        status=payload.status,
        priority=payload.priority,
    )
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return _to_out(topic)


@router.post("/bulk")
def create_topics_bulk(payload: TopicBulkCreate, db: Session = Depends(get_db)):
    ch = db.query(Channel).filter(Channel.id == payload.channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Selected channel does not exist")

    created = []
    skipped_duplicates = []
    for raw_title in payload.titles:
        title = raw_title.strip()
        if len(title) < 3:
            continue
        norm = normalize_title(title)
        if db.query(Topic).filter_by(channel_id=payload.channel_id, normalized_title=norm).first():
            skipped_duplicates.append(title)
            continue
        t = Topic(
            channel_id=payload.channel_id,
            title=title,
            normalized_title=norm,
            description=payload.description.strip(),
            status="pending",
            priority=payload.priority,
        )
        db.add(t)
        db.flush()
        created.append(_to_out(t))
    db.commit()
    return {
        "created_count": len(created),
        "skipped_duplicates": skipped_duplicates,
        "created": created,
    }


@router.post("/import-csv")
async def import_topics_csv(
    channel_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    ch = db.query(Channel).filter(Channel.id == channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Selected channel does not exist")

    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "title" not in [f.strip().lower() for f in reader.fieldnames]:
        # Fallback: treat each non-empty line as a topic title
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        rows = [{"title": line, "description": "", "research_notes": ""} for line in lines]
    else:
        rows = []
        for row in reader:
            lowered = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            if lowered.get("title"):
                rows.append(lowered)

    created_count = 0
    duplicates = []
    for row in rows:
        title = row.get("title", "").strip()
        if len(title) < 3:
            continue
        norm = normalize_title(title)
        if db.query(Topic).filter_by(channel_id=channel_id, normalized_title=norm).first():
            duplicates.append(title)
            continue
        status = row.get("status", "pending").lower()
        if status not in VALID_STATUSES:
            status = "pending"
        db.add(
            Topic(
                channel_id=channel_id,
                title=title,
                normalized_title=norm,
                description=row.get("description", ""),
                research_notes=row.get("research_notes", ""),
                status=status,
            )
        )
        created_count += 1
    db.commit()
    return {
        "created_count": created_count,
        "skipped_duplicates": duplicates,
        "filename": file.filename,
    }


@router.patch("/{topic_id}", response_model=TopicOut)
def update_topic(topic_id: int, payload: TopicUpdate, db: Session = Depends(get_db)):
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    if payload.status is not None and payload.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {sorted(VALID_STATUSES)}")

    data = payload.model_dump(exclude_unset=True)
    if "title" in data:
        data["title"] = data["title"].strip()
        data["normalized_title"] = normalize_title(data["title"])
    for key, val in data.items():
        setattr(topic, key, val)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A topic with this title already exists in the selected channel.")

    db.refresh(topic)
    return _to_out(topic)


@router.delete("/{topic_id}")
def delete_topic(topic_id: int, db: Session = Depends(get_db)):
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    db.delete(topic)
    db.commit()
    return {"deleted": True, "id": topic_id}
