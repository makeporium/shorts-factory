import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional


def find_ffmpeg() -> Optional[str]:
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    return None


def find_ffprobe() -> Optional[str]:
    system_ffprobe = shutil.which("ffprobe")
    if system_ffprobe:
        return system_ffprobe
    ffmpeg = find_ffmpeg()
    if ffmpeg:
        candidate = Path(ffmpeg).with_name("ffprobe.exe")
        if candidate.exists():
            return str(candidate)
        candidate_nix = Path(ffmpeg).with_name("ffprobe")
        if candidate_nix.exists():
            return str(candidate_nix)
    return None


def find_piper() -> Optional[str]:
    return shutil.which("piper")


def _package_available(name: str) -> bool:
    try:
        __import__(name)
        return True
    except Exception:
        return False


def get_environment_status() -> Dict[str, Any]:
    ffmpeg_path = find_ffmpeg()
    ffprobe_path = find_ffprobe()
    piper_path = find_piper()
    edge_tts_ok = _package_available("edge_tts")
    pillow_ok = _package_available("PIL")

    ffmpeg_version = None
    if ffmpeg_path:
        try:
            proc = subprocess.run(
                [ffmpeg_path, "-version"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.stdout:
                ffmpeg_version = proc.stdout.splitlines()[0].strip()
        except Exception:
            ffmpeg_version = "detected"

    return {
        "ffmpeg": {
            "available": bool(ffmpeg_path),
            "path": ffmpeg_path,
            "version": ffmpeg_version,
            "source": "system" if shutil.which("ffmpeg") else ("imageio-ffmpeg" if ffmpeg_path else None),
        },
        "ffprobe": {
            "available": bool(ffprobe_path),
            "path": ffprobe_path,
            "note": None if ffprobe_path else "Not found in PATH. Media inspection can fall back to FFmpeg stderr until FFprobe is installed.",
        },
        "piper_tts": {
            "available": bool(piper_path),
            "path": piper_path,
            "note": None if piper_path else "Optional local TTS binary not installed. Manual audio import and optional edge-tts remain available.",
        },
        "edge_tts": {
            "available": edge_tts_ok,
            "note": "Available as a free fallback TTS provider (requires internet)." if edge_tts_ok else "Not installed.",
        },
        "pillow": {
            "available": pillow_ok,
        },
    }
