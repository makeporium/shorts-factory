from pathlib import Path
import json
import os
from typing import Dict, Any

# Project root: .../TY
ROOT_DIR = Path(__file__).resolve().parents[3]
STORAGE_DIR = ROOT_DIR / "storage"
CONFIG_DIR = ROOT_DIR / "config"

ASSETS_DIR = STORAGE_DIR / "assets"
AUDIO_DIR = STORAGE_DIR / "audio"
PROJECTS_DIR = STORAGE_DIR / "projects"
RENDERS_DIR = STORAGE_DIR / "renders"
THUMBNAILS_DIR = STORAGE_DIR / "thumbnails"
EXPORTS_DIR = STORAGE_DIR / "exports"
TEMP_DIR = STORAGE_DIR / "temp"

DB_PATH = STORAGE_DIR / "shorts_factory.db"
SECRETS_PATH = STORAGE_DIR / ".secrets.json"

SECRET_KEY_NAMES = (
    "pexels_api_key",
    "pixabay_api_key",
    "openai_api_key",
    "gemini_api_key",
    "youtube_client_id",
    "youtube_client_secret",
)


def ensure_directories() -> None:
    for d in (
        STORAGE_DIR,
        ASSETS_DIR,
        AUDIO_DIR,
        PROJECTS_DIR,
        RENDERS_DIR,
        THUMBNAILS_DIR,
        EXPORTS_DIR,
        TEMP_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)


def load_secrets() -> Dict[str, str]:
    """Load optional local API keys from storage/.secrets.json (never logged or committed)."""
    data: Dict[str, str] = {}
    if SECRETS_PATH.exists():
        try:
            raw = json.loads(SECRETS_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for key in SECRET_KEY_NAMES:
                    val = raw.get(key)
                    if isinstance(val, str) and val.strip():
                        data[key] = val.strip()
        except Exception:
            pass
    # Fallback to environment variables if not set in file
    for key in SECRET_KEY_NAMES:
        if key not in data:
            env_val = os.getenv(key.upper(), "").strip()
            if env_val:
                data[key] = env_val
    return data


def save_secrets(updates: Dict[str, Any]) -> Dict[str, bool]:
    """Update local secrets file without returning raw secret values."""
    ensure_directories()
    current: Dict[str, str] = {}
    if SECRETS_PATH.exists():
        try:
            raw = json.loads(SECRETS_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                current = {k: str(v).strip() for k, v in raw.items() if k in SECRET_KEY_NAMES and v}
        except Exception:
            current = {}

    for key, val in updates.items():
        if key not in SECRET_KEY_NAMES:
            continue
        if val is None or (isinstance(val, str) and val.strip() == ""):
            current.pop(key, None)
        elif isinstance(val, str):
            current[key] = val.strip()

    SECRETS_PATH.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return get_secret_status()


def get_secret_status() -> Dict[str, bool]:
    secrets = load_secrets()
    return {key: bool(secrets.get(key)) for key in SECRET_KEY_NAMES}
