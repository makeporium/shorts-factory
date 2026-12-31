import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional
import urllib.parse
import urllib.request
import json
from app.core.config import load_secrets, ASSETS_DIR, ensure_directories
from app.services.voice.tts import probe_media_duration


def _http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 12) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "ShortsFactory/0.3 (local)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def search_wikimedia(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    """Search Wikimedia Commons images/photos (no API key required)."""
    q = urllib.parse.quote(query.strip())
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&format=json"
        f"&generator=search&gsrnamespace=6&gsrsearch={q}&gsrlimit={limit}"
        f"&prop=imageinfo&iiprop=url|size|mime|extmetadata"
    )
    data = _http_get_json(url)
    pages = (data.get("query") or {}).get("pages") or {}
    results: List[Dict[str, Any]] = []
    for page in pages.values():
        info_list = page.get("imageinfo") or []
        if not info_list:
            continue
        info = info_list[0]
        mime = str(info.get("mime", ""))
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        ext = info.get("extmetadata") or {}
        artist = (ext.get("Artist") or {}).get("value", "Wikimedia contributor")
        lic_name = (ext.get("LicenseShortName") or {}).get("value", "Wikimedia Commons License")
        lic_url = (ext.get("LicenseUrl") or {}).get("value", "")
        w = info.get("width")
        h = info.get("height")
        orient = "portrait" if (w and h and h > w) else ("landscape" if (w and h and w > h) else "square")
        results.append({
            "external_id": f"wm_{page.get('pageid')}",
            "title": str(page.get("title", "")).replace("File:", "").strip(),
            "media_type": "image",
            "source_platform": "wikimedia",
            "source_url": info.get("descriptionurl") or info.get("url", ""),
            "download_url": info.get("url", ""),
            "preview_url": info.get("url", ""),
            "creator": str(artist)[:180],
            "license_name": str(lic_name),
            "license_url": str(lic_url),
            "attribution_required": "cc by" in str(lic_name).lower(),
            "width": w,
            "height": h,
            "duration_sec": None,
            "orientation": orient,
        })
    return results


def search_pexels(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    key = load_secrets().get("pexels_api_key")
    if not key:
        return []
    q = urllib.parse.quote(query.strip())
    url = f"https://api.pexels.com/videos/search?query={q}&per_page={limit}&orientation=portrait"
    data = _http_get_json(url, headers={"Authorization": key, "User-Agent": "ShortsFactory/0.3"})
    results: List[Dict[str, Any]] = []
    for v in data.get("videos", []):
        files = sorted(v.get("video_files") or [], key=lambda f: f.get("width") or 0, reverse=True)
        chosen = next((f for f in files if (f.get("height") or 0) >= 720 and f.get("file_type") == "video/mp4"), files[0] if files else None)
        if not chosen:
            continue
        w, h = chosen.get("width"), chosen.get("height")
        orient = "portrait" if (w and h and h > w) else ("landscape" if (w and h and w > h) else "square")
        results.append({
            "external_id": f"pexels_{v.get('id')}",
            "title": f"Pexels clip #{v.get('id')} — {query}",
            "media_type": "video",
            "source_platform": "pexels",
            "source_url": v.get("url", ""),
            "download_url": chosen.get("link", ""),
            "preview_url": v.get("image", ""),
            "creator": (v.get("user") or {}).get("name", "Pexels creator"),
            "license_name": "Pexels License",
            "license_url": "https://www.pexels.com/license/",
            "attribution_required": False,
            "width": w,
            "height": h,
            "duration_sec": float(v.get("duration") or 0),
            "orientation": orient,
        })
    return results


def search_pixabay(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    key = load_secrets().get("pixabay_api_key")
    if not key:
        return []
    q = urllib.parse.quote(query.strip())
    url = f"https://pixabay.com/api/videos/?key={key}&q={q}&per_page={limit}"
    data = _http_get_json(url)
    results: List[Dict[str, Any]] = []
    for v in data.get("hits", []):
        videos = v.get("videos") or {}
        chosen = videos.get("large") or videos.get("medium") or videos.get("small")
        if not chosen or not chosen.get("url"):
            continue
        w, h = chosen.get("width"), chosen.get("height")
        orient = "portrait" if (w and h and h > w) else ("landscape" if (w and h and w > h) else "square")
        results.append({
            "external_id": f"pixabay_{v.get('id')}",
            "title": v.get("tags") or f"Pixabay clip #{v.get('id')}",
            "media_type": "video",
            "source_platform": "pixabay",
            "source_url": v.get("pageURL", ""),
            "download_url": chosen.get("url", ""),
            "preview_url": chosen.get("thumbnail", ""),
            "creator": v.get("user", "Pixabay creator"),
            "license_name": "Pixabay Content License",
            "license_url": "https://pixabay.com/service/license-summary/",
            "attribution_required": False,
            "width": w,
            "height": h,
            "duration_sec": float(v.get("duration") or 0),
            "orientation": orient,
        })
    return results


def search_all_sources(query: str, sources: Optional[List[str]] = None, limit: int = 8) -> Dict[str, Any]:
    enabled = sources or ["pexels", "pixabay", "wikimedia"]
    items: List[Dict[str, Any]] = []
    notes: List[str] = []
    secrets = load_secrets()

    if "pexels" in enabled:
        if secrets.get("pexels_api_key"):
            try:
                items.extend(search_pexels(query, limit=limit))
            except Exception as e:
                notes.append(f"Pexels search failed: {e}")
        else:
            notes.append("Pexels skipped (no API key configured in Settings).")

    if "pixabay" in enabled:
        if secrets.get("pixabay_api_key"):
            try:
                items.extend(search_pixabay(query, limit=limit))
            except Exception as e:
                notes.append(f"Pixabay search failed: {e}")
        else:
            notes.append("Pixabay skipped (no API key configured in Settings).")

    if "wikimedia" in enabled:
        try:
            items.extend(search_wikimedia(query, limit=limit))
        except Exception as e:
            notes.append(f"Wikimedia search failed: {e}")

    return {"query": query, "results": items, "notes": notes}


def download_remote_asset(download_url: str, media_type: str = "image") -> Path:
    ensure_directories()
    parsed = urllib.parse.urlparse(download_url)
    ext = Path(parsed.path).suffix.lower()
    if ext not in (".mp4", ".mov", ".webm", ".jpg", ".jpeg", ".png", ".webp"):
        ext = ".mp4" if media_type == "video" else ".jpg"
    dest = ASSETS_DIR / f"stock_{uuid.uuid4().hex[:10]}{ext}"
    req = urllib.request.Request(download_url, headers={"User-Agent": "ShortsFactory/0.3 (local)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        dest.write_bytes(resp.read())
    return dest
