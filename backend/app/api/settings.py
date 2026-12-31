from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import ApplicationSettings, VoiceProfile, CaptionConfiguration
from app.core.config import get_secret_status, save_secrets, DB_PATH, STORAGE_DIR
from app.core.tools import get_environment_status
from app.schemas.common import SettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    rows = db.query(ApplicationSettings).all()
    settings_map = {r.key: r.value for r in rows}
    voices = db.query(VoiceProfile).order_by(VoiceProfile.id.asc()).all()
    captions = db.query(CaptionConfiguration).order_by(CaptionConfiguration.id.asc()).all()

    return {
        "settings": settings_map,
        "secrets_configured": get_secret_status(),
        "environment": get_environment_status(),
        "paths": {
            "database": str(DB_PATH),
            "storage": str(STORAGE_DIR),
        },
        "voice_profiles": [
            {
                "id": v.id,
                "name": v.name,
                "provider": v.provider,
                "voice_id": v.voice_id,
                "language": v.language,
                "speed": v.speed,
                "description": v.description,
                "is_default": v.is_default,
            }
            for v in voices
        ],
        "caption_styles": [
            {
                "id": c.id,
                "style_key": c.style_key,
                "name": c.name,
                "font_family": c.font_family,
                "font_size": c.font_size,
                "primary_color": c.primary_color,
                "highlight_color": c.highlight_color,
                "position": c.position,
                "animation": c.animation,
            }
            for c in captions
        ],
    }


@router.patch("")
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)):
    for key, val in payload.settings.items():
        row = db.query(ApplicationSettings).filter_by(key=key).first()
        if row:
            row.value = val
        else:
            db.add(ApplicationSettings(key=key, value=val))
    db.commit()

    secret_status = get_secret_status()
    if payload.secrets:
        secret_status = save_secrets(payload.secrets)

    return {
        "updated": True,
        "secrets_configured": secret_status,
    }
