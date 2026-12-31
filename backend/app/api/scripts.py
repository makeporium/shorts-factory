from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import Script, Scene, Topic, StockAsset
from app.services.scripting.planner import (
    assemble_full_text,
    build_video_prompt,
    estimate_words_and_duration,
    plan_scenes_from_script,
    parse_pasted_script,
)

router = APIRouter(prefix="/api/scripts", tags=["scripts"])


class ScriptCreate(BaseModel):
    topic_id: int
    hook: str = ""
    introduction: str = ""
    main_explanation: str = ""
    supporting_facts: str = ""
    conclusion: str = ""
    cta: str = ""
    target_duration_sec: int = Field(default=45, ge=25, le=60)
    source_mode: str = "manual"


class ScriptUpdate(BaseModel):
    hook: Optional[str] = None
    introduction: Optional[str] = None
    main_explanation: Optional[str] = None
    supporting_facts: Optional[str] = None
    conclusion: Optional[str] = None
    cta: Optional[str] = None
    target_duration_sec: Optional[int] = Field(default=None, ge=25, le=60)
    status: Optional[str] = None


class ParsePasteRequest(BaseModel):
    raw_text: str


class SceneUpdate(BaseModel):
    narration_text: Optional[str] = None
    visual_description: Optional[str] = None
    search_keywords: Optional[List[str]] = None
    estimated_duration_sec: Optional[float] = Field(default=None, ge=1.5, le=20.0)
    transition_type: Optional[str] = None
    caption_text: Optional[str] = None
    selected_asset_id: Optional[int] = None


def _serialize_scene(sc: Scene) -> Dict[str, Any]:
    return {
        "id": sc.id,
        "script_id": sc.script_id,
        "scene_number": sc.scene_number,
        "narration_text": sc.narration_text,
        "visual_description": sc.visual_description,
        "search_keywords": sc.search_keywords or [],
        "footage_category": sc.footage_category,
        "estimated_duration_sec": sc.estimated_duration_sec,
        "transition_type": sc.transition_type,
        "caption_text": sc.caption_text,
        "video_prompt": build_video_prompt(sc.narration_text, sc.visual_description, sc.footage_category),
        "graphics_instructions": sc.graphics_instructions or {},
        "selected_asset_id": sc.selected_asset_id,
        "selected_asset": {
            "id": sc.selected_asset.id,
            "title": sc.selected_asset.title,
            "media_type": sc.selected_asset.media_type,
            "source_platform": sc.selected_asset.source_platform,
            "license_name": sc.selected_asset.license_name,
            "file_path": sc.selected_asset.file_path,
        }
        if sc.selected_asset
        else None,
    }


def _serialize_script(s: Script, include_scenes: bool = True) -> Dict[str, Any]:
    data = {
        "id": s.id,
        "topic_id": s.topic_id,
        "topic_title": s.topic.title if s.topic else None,
        "channel_id": s.topic.channel_id if s.topic else None,
        "channel_name": s.topic.channel.name if s.topic and s.topic.channel else None,
        "channel_accent": s.topic.channel.accent_color if s.topic and s.topic.channel else "#F59E0B",
        "version": s.version,
        "hook": s.hook,
        "introduction": s.introduction,
        "main_explanation": s.main_explanation,
        "supporting_facts": s.supporting_facts,
        "conclusion": s.conclusion,
        "cta": s.cta,
        "full_text": s.full_text,
        "word_count": s.word_count,
        "estimated_duration_sec": s.estimated_duration_sec,
        "target_duration_sec": s.target_duration_sec,
        "source_mode": s.source_mode,
        "status": s.status,
        "scenes_count": len(s.scenes),
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
    }
    if include_scenes:
        data["scenes"] = [_serialize_scene(sc) for sc in s.scenes]
    return data


@router.get("")
def list_scripts(db: Session = Depends(get_db)):
    rows = db.query(Script).order_by(Script.updated_at.desc()).all()
    return [_serialize_script(s, include_scenes=False) for s in rows]


@router.get("/{script_id}")
def get_script(script_id: int, db: Session = Depends(get_db)):
    s = db.query(Script).filter(Script.id == script_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Script not found")
    return _serialize_script(s, include_scenes=True)


@router.post("/parse-paste")
def parse_paste(payload: ParsePasteRequest):
    sections = parse_pasted_script(payload.raw_text)
    full = assemble_full_text(**sections)
    stats = estimate_words_and_duration(full)
    return {"sections": sections, "full_text": full, **stats}


@router.post("", status_code=201)
def create_script(payload: ScriptCreate, db: Session = Depends(get_db)):
    topic = db.query(Topic).filter(Topic.id == payload.topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    version = db.query(Script).filter_by(topic_id=payload.topic_id).count() + 1
    full_text = assemble_full_text(
        payload.hook,
        payload.introduction,
        payload.main_explanation,
        payload.supporting_facts,
        payload.conclusion,
        payload.cta,
    )
    stats = estimate_words_and_duration(full_text)

    s = Script(
        topic_id=payload.topic_id,
        version=version,
        hook=payload.hook.strip(),
        introduction=payload.introduction.strip(),
        main_explanation=payload.main_explanation.strip(),
        supporting_facts=payload.supporting_facts.strip(),
        conclusion=payload.conclusion.strip(),
        cta=payload.cta.strip(),
        full_text=full_text,
        word_count=stats["word_count"],
        estimated_duration_sec=stats["estimated_duration_sec"],
        target_duration_sec=payload.target_duration_sec,
        source_mode=payload.source_mode,
        status="draft",
    )
    db.add(s)
    if topic.status == "pending":
        topic.status = "scripted"
    db.commit()
    db.refresh(s)
    return _serialize_script(s)


@router.patch("/{script_id}")
def update_script(script_id: int, payload: ScriptUpdate, db: Session = Depends(get_db)):
    s = db.query(Script).filter(Script.id == script_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Script not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(s, field, value.strip() if isinstance(value, str) else value)

    s.full_text = assemble_full_text(
        s.hook, s.introduction, s.main_explanation, s.supporting_facts, s.conclusion, s.cta
    )
    stats = estimate_words_and_duration(s.full_text)
    s.word_count = stats["word_count"]
    s.estimated_duration_sec = stats["estimated_duration_sec"]
    db.commit()
    db.refresh(s)
    return _serialize_script(s)


@router.post("/{script_id}/approve")
def approve_script(script_id: int, db: Session = Depends(get_db)):
    s = db.query(Script).filter(Script.id == script_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Script not found")
    if s.word_count < 20:
        raise HTTPException(status_code=400, detail="Script is too short to approve (minimum ~20 words).")
    s.status = "approved"
    if s.topic:
        s.topic.status = "scripted"
    db.commit()
    db.refresh(s)
    return _serialize_script(s)


@router.post("/{script_id}/plan-scenes")
def plan_scenes(script_id: int, db: Session = Depends(get_db)):
    s = db.query(Script).filter(Script.id == script_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Script not found")

    sections = {
        "hook": s.hook,
        "introduction": s.introduction,
        "main_explanation": s.main_explanation,
        "supporting_facts": s.supporting_facts,
        "conclusion": s.conclusion,
        "cta": s.cta,
    }
    channel = s.topic.channel if s.topic else None
    plan = plan_scenes_from_script(
        sections=sections,
        topic_title=s.topic.title if s.topic else "",
        editing_style=channel.editing_style if channel else "cinematic_documentary",
        channel_category=channel.category if channel else "documentary",
    )
    if not plan.scenes:
        raise HTTPException(status_code=400, detail="No narration text available to split into scenes.")

    # Replace existing scenes cleanly
    db.query(Scene).filter(Scene.script_id == s.id).delete()
    for p in plan.scenes:
        db.add(
            Scene(
                script_id=s.id,
                scene_number=p.scene_number,
                narration_text=p.narration_text,
                visual_description=p.visual_description,
                search_keywords=p.search_keywords,
                footage_category=p.footage_category,
                estimated_duration_sec=p.estimated_duration_sec,
                transition_type=p.transition_type,
                caption_text=p.caption_text,
                graphics_instructions=p.graphics_instructions,
            )
        )
    db.commit()
    db.refresh(s)
    return _serialize_script(s)


@router.patch("/scenes/{scene_id}")
def update_scene(scene_id: int, payload: SceneUpdate, db: Session = Depends(get_db)):
    sc = db.query(Scene).filter(Scene.id == scene_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail="Scene not found")

    data = payload.model_dump(exclude_unset=True)
    if "selected_asset_id" in data and data["selected_asset_id"] is not None:
        asset = db.query(StockAsset).filter(StockAsset.id == data["selected_asset_id"]).first()
        if not asset:
            raise HTTPException(status_code=404, detail="Selected stock asset not found")

    for k, v in data.items():
        setattr(sc, k, v)
    db.commit()
    db.refresh(sc)
    return _serialize_scene(sc)
