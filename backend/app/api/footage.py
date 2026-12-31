import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.session import get_db
from app.models.entities import StockAsset, AssetUsage
from app.services.footage.search import search_all_sources, download_remote_asset
from app.services.footage.matcher import rank_candidates
from app.services.voice.tts import probe_media_duration

router = APIRouter(prefix="/api/footage", tags=["footage"])


class FootageSearchRequest(BaseModel):
    query: str
    scene_description: str = ""
    keywords: List[str] = []
    sources: Optional[List[str]] = None
    target_duration_sec: float = 5.0
    limit: int = 8


class FootageImportRequest(BaseModel):
    external_id: str
    title: str
    media_type: str = "image"
    source_platform: str
    source_url: str
    download_url: str
    creator: str = ""
    license_name: str
    license_url: str = ""
    attribution_required: bool = False
    width: Optional[int] = None
    height: Optional[int] = None
    duration_sec: Optional[float] = None
    orientation: str = "unknown"


@router.post("/search")
def search_footage(payload: FootageSearchRequest, db: Session = Depends(get_db)):
    if not payload.query.strip():
        raise HTTPException(status_code=400, detail="Search query is required.")
    raw = search_all_sources(payload.query, sources=payload.sources, limit=payload.limit)

    # Usage counts from AssetUsage to penalize over-reused footage
    usage_rows = (
        db.query(StockAsset.source_url, func.count(AssetUsage.id))
        .outerjoin(AssetUsage, AssetUsage.asset_id == StockAsset.id)
        .group_by(StockAsset.source_url)
        .all()
    )
    usage_counts = {url: cnt for url, cnt in usage_rows if url}

    ranked = rank_candidates(
        raw["results"],
        scene_description=payload.scene_description or payload.query,
        keywords=payload.keywords or payload.query.split(),
        target_duration_sec=payload.target_duration_sec,
        usage_counts=usage_counts,
    )
    return {"query": payload.query, "results": ranked, "notes": raw["notes"]}


@router.post("/download", status_code=201)
def download_and_register(payload: FootageImportRequest, db: Session = Depends(get_db)):
    if not payload.source_url.strip() or not payload.license_name.strip():
        raise HTTPException(status_code=400, detail="source_url and license_name are required.")
    try:
        local_path = download_remote_asset(payload.download_url, media_type=payload.media_type)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Download failed: {e}")

    dur = payload.duration_sec or (probe_media_duration(local_path) if payload.media_type == "video" else None)
    asset = StockAsset(
        asset_uid=f"{payload.external_id}_{uuid.uuid4().hex[:6]}",
        title=payload.title[:250],
        file_path=str(local_path),
        media_type=payload.media_type,
        source_platform=payload.source_platform,
        source_url=payload.source_url,
        creator=payload.creator[:180],
        license_name=payload.license_name[:150],
        license_url=payload.license_url,
        attribution_required=payload.attribution_required,
        duration_sec=dur,
        width=payload.width,
        height=payload.height,
        orientation=payload.orientation,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {
        "id": asset.id,
        "title": asset.title,
        "source_platform": asset.source_platform,
        "license_name": asset.license_name,
        "file_path": asset.file_path,
    }
