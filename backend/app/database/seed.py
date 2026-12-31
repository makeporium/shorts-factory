import json
from sqlalchemy.orm import Session
from app.core.config import CONFIG_DIR
from app.models.entities import (
    Channel,
    CaptionConfiguration,
    VoiceProfile,
    ApplicationSettings,
)


def seed_database(db: Session) -> None:
    """Idempotently seed channels, caption styles, default voice profiles, and app settings."""
    # 1. Seed Caption Configurations
    styles_file = CONFIG_DIR / "styles" / "default_styles.json"
    if styles_file.exists():
        styles_data = json.loads(styles_file.read_text(encoding="utf-8"))
        for style in styles_data.get("caption_styles", []):
            exists = db.query(CaptionConfiguration).filter_by(style_key=style["id"]).first()
            if not exists:
                db.add(
                    CaptionConfiguration(
                        style_key=style["id"],
                        name=style["name"],
                        font_family=style["font_family"],
                        font_size=style["font_size"],
                        primary_color=style["primary_color"],
                        highlight_color=style["highlight_color"],
                        outline_color=style["outline_color"],
                        outline_width=style["outline_width"],
                        background_box=style["background_box"],
                        position=style["position"],
                        animation=style["animation"],
                        safe_margin_bottom=style["safe_margin_bottom"],
                    )
                )
        db.commit()

    # 2. Seed Voice Profiles (local-first, zero-budget)
    default_voices = [
        {
            "name": "Manual Audio Import",
            "provider": "manual_import",
            "voice_id": "manual",
            "language": "en",
            "speed": 1.0,
            "description": "Import any locally recorded or externally generated narration (WAV/MP3/M4A).",
            "is_default": False,
        },
        {
            "name": "Edge Documentary (Male - US)",
            "provider": "edge_tts",
            "voice_id": "en-US-AndrewMultilingualNeural",
            "language": "en-US",
            "speed": 1.0,
            "description": "Free neural voice fallback via edge-tts (requires internet when generating).",
            "is_default": True,
        },
        {
            "name": "Edge Explainer (Male - IN)",
            "provider": "edge_tts",
            "voice_id": "en-IN-PrabhatNeural",
            "language": "en-IN",
            "speed": 1.0,
            "description": "Clear Indian-English narration well-suited for India Explained and Business Stories.",
            "is_default": False,
        },
        {
            "name": "Piper Local (Offline)",
            "provider": "piper",
            "voice_id": "en_US-lessac-medium",
            "language": "en-US",
            "speed": 1.0,
            "description": "Fully offline neural TTS via local Piper binary (when installed).",
            "is_default": False,
        },
    ]
    for v in default_voices:
        if not db.query(VoiceProfile).filter_by(name=v["name"]).first():
            db.add(VoiceProfile(**v))
    db.commit()

    default_voice = db.query(VoiceProfile).filter_by(is_default=True).first()

    # 3. Seed 5 Predefined Channels
    channels_file = CONFIG_DIR / "channels" / "default_channels.json"
    if channels_file.exists():
        channels_data = json.loads(channels_file.read_text(encoding="utf-8"))
        for ch in channels_data.get("channels", []):
            exists = db.query(Channel).filter_by(slug=ch["slug"]).first()
            if not exists:
                db.add(
                    Channel(
                        slug=ch["slug"],
                        name=ch["name"],
                        category=ch["category"],
                        description=ch["description"],
                        accent_color=ch["accent_color"],
                        primary_font=ch["primary_font"],
                        caption_style=ch["caption_style"],
                        editing_style=ch["editing_style"],
                        transition_style=ch["transition_style"],
                        pacing=ch["pacing"],
                        music_preference=ch["music_preference"],
                        script_style=ch["script_style"],
                        seo_preferences=ch.get("seo_preferences", {}),
                        voice_profile_id=default_voice.id if default_voice else None,
                        weekly_target=ch.get("weekly_target", 3),
                        is_enabled=True,
                    )
                )
        db.commit()

    # 4. Seed Application Settings (non-secret)
    default_settings = {
        "max_render_concurrency": 1,
        "default_target_duration_sec": 45,
        "min_duration_sec": 25,
        "max_duration_sec": 60,
        "output_resolution": {"width": 1080, "height": 1920, "fps": 30},
        "monthly_production_target": 60,
        "ollama_base_url": "http://127.0.0.1:11434",
        "auto_quality_check": True,
    }
    for key, val in default_settings.items():
        if not db.query(ApplicationSettings).filter_by(key=key).first():
            db.add(ApplicationSettings(key=key, value=val))
    db.commit()
