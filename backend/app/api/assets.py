import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core.config import ASSETS_DIR, AUDIO_DIR, RENDERS_DIR, EXPORTS_DIR, ensure_directories
from app.models.entities import StockAsset, Scene
from app.services.rendering.graphics import generate_documentary_card
from app.services.voice.tts import probe_media_duration

router = APIRouter(prefix="/api", tags=["assets-and-media"])

ALLOWED_MEDIA_DIRS = {
    "assets": ASSETS_DIR,
    "audio": AUDIO_DIR,
    "renders": RENDERS_DIR,
    "exports": EXPORTS_DIR,
}


def _serialize_asset(a: StockAsset):
    return {
        "id": a.id,
        "asset_uid": a.asset_uid,
        "title": a.title,
        "media_type": a.media_type,
        "source_platform": a.source_platform,
        "source_url": a.source_url,
        "creator": a.creator,
        "license_name": a.license_name,
        "license_url": a.license_url,
        "attribution_required": a.attribution_required,
        "duration_sec": a.duration_sec,
        "width": a.width,
        "height": a.height,
        "orientation": a.orientation,
        "file_path": a.file_path,
        "preview_url": f"/api/media/assets/{Path(a.file_path).name}" if a.file_path else None,
        "download_date": a.download_date.isoformat() if a.download_date else None,
    }


@router.get("/assets")
def list_assets(db: Session = Depends(get_db)):
    rows = db.query(StockAsset).order_by(StockAsset.download_date.desc()).all()
    return [_serialize_asset(a) for a in rows]


@router.post("/assets/upload", status_code=201)
async def upload_asset(
    file: UploadFile = File(...),
    title: str = Form(""),
    media_type: str = Form("video"),
    source_platform: str = Form("manual"),
    source_url: str = Form(...),
    creator: str = Form(""),
    license_name: str = Form(...),
    license_url: str = Form(""),
    attribution_required: bool = Form(False),
    db: Session = Depends(get_db),
):
    ensure_directories()
    if not source_url.strip() or not license_name.strip():
        raise HTTPException(
            status_code=400,
            detail="Asset licensing rule: source_url and license_name are required for every imported asset.",
        )

    ext = Path(file.filename or "clip.mp4").suffix.lower() or ".mp4"
    uid = uuid.uuid4().hex[:12]
    safe_name = f"{uid}{ext}"
    dest = ASSETS_DIR / safe_name

    content = await file.read()
    dest.write_bytes(content)

    dur = probe_media_duration(dest) if media_type in ("video", "audio") else None

    asset = StockAsset(
        asset_uid=f"manual_{uid}",
        title=title.strip() or (file.filename or safe_name),
        file_path=str(dest),
        media_type=media_type,
        source_platform=source_platform,
        source_url=source_url.strip(),
        creator=creator.strip(),
        license_name=license_name.strip(),
        license_url=license_url.strip(),
        attribution_required=attribution_required,
        duration_sec=dur,
        orientation="portrait" if media_type == "image" else "unknown",
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return _serialize_asset(asset)


@router.post("/assets/generate-card/{scene_id}", status_code=201)
def generate_scene_card(scene_id: int, db: Session = Depends(get_db)):
    """Generate a licensed original 1080x1920 documentary graphic card for a scene."""
    sc = db.query(Scene).filter(Scene.id == scene_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail="Scene not found")

    script = sc.script
    channel = script.topic.channel if script and script.topic else None
    total_scenes = len(script.scenes) if script else 1
    gi = sc.graphics_instructions or {}

    uid = uuid.uuid4().hex[:10]
    filename = f"card_s{script.id}_n{sc.scene_number}_{uid}.png"
    out_path = ASSETS_DIR / filename

    generate_documentary_card(
        output_path=out_path,
        scene_number=sc.scene_number,
        total_scenes=total_scenes,
        channel_name=channel.name if channel else "Shorts Factory",
        accent_hex=channel.accent_color if channel else "#F59E0B",
        label=gi.get("card_label", "DOCUMENTARY"),
        headline=gi.get("headline", f"SCENE {sc.scene_number}"),
        subtext=gi.get("subtext", sc.narration_text),
        stat_badge=gi.get("stat_badge"),
        editing_style=channel.editing_style if channel else "cinematic_documentary",
    )

    asset = StockAsset(
        asset_uid=f"graphic_{uid}",
        title=f"Editorial Card — Scene {sc.scene_number}: {gi.get('headline', '')[:40]}",
        file_path=str(out_path),
        media_type="graphic",
        source_platform="generated_graphic",
        source_url="local://shorts-factory/pillow-generator",
        creator="Shorts Factory Local Graphics Engine",
        license_name="Original Local Composition (CC0 / Owned)",
        license_url="",
        attribution_required=False,
        width=1080,
        height=1920,
        orientation="portrait",
        tags=sc.search_keywords or [],
    )
    db.add(asset)
    db.flush()
    sc.selected_asset_id = asset.id
    db.commit()
    db.refresh(asset)
    return _serialize_asset(asset)


@router.delete("/assets/{asset_id}")
def delete_asset(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(StockAsset).filter(StockAsset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    p = Path(asset.file_path)
    if p.exists() and str(p).startswith(str(ASSETS_DIR)):
        p.unlink(missing_ok=True)
    db.delete(asset)
    db.commit()
    return {"deleted": True, "id": asset_id}


@router.get("/media/{kind}/{filename}")
def serve_media(kind: str, filename: str):
    if kind not in ALLOWED_MEDIA_DIRS:
        raise HTTPException(status_code=404, detail="Unknown media folder")
    # Prevent path traversal
    safe_name = Path(filename).name
    target = ALLOWED_MEDIA_DIRS[kind] / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="Media file not found")
    return FileResponse(str(target))
