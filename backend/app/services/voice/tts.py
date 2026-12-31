import asyncio
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional
from app.core.tools import find_ffmpeg, find_piper


def probe_media_duration(file_path: Path) -> Optional[float]:
    """Read exact duration of audio/video using FFmpeg stderr (works even without ffprobe)."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg or not file_path.exists():
        return None
    proc = subprocess.run(
        [ffmpeg, "-i", str(file_path)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    stderr = proc.stderr or ""
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if not m:
        return None
    hours, mins, secs = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return round(hours * 3600 + mins * 60 + secs, 3)


def probe_video_specs(file_path: Path) -> Dict[str, Any]:
    """Inspect rendered MP4 properties via FFmpeg stderr."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg or not file_path.exists():
        return {"exists": False}

    proc = subprocess.run(
        [ffmpeg, "-i", str(file_path)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    stderr = proc.stderr or ""
    dur = probe_media_duration(file_path)
    res_match = re.search(r"Video:.*?,\s*(\d{2,5})x(\d{2,5})", stderr)
    fps_match = re.search(r"(\d+(?:\.\d+)?)\s*fps", stderr)
    codec_match = re.search(r"Video:\s*([a-zA-Z0-9_]+)", stderr)
    audio_match = re.search(r"Audio:\s*([a-zA-Z0-9_]+)", stderr)

    return {
        "exists": True,
        "size_bytes": file_path.stat().st_size,
        "duration_sec": dur,
        "width": int(res_match.group(1)) if res_match else None,
        "height": int(res_match.group(2)) if res_match else None,
        "fps": float(fps_match.group(1)) if fps_match else None,
        "video_codec": codec_match.group(1) if codec_match else None,
        "audio_codec": audio_match.group(1) if audio_match else None,
        "has_audio": bool(audio_match),
    }


def _rate_from_speed(speed: float) -> str:
    pct = int(round((speed - 1.0) * 100))
    return f"+{pct}%" if pct >= 0 else f"{pct}%"


def _sapi_rate_from_speed(speed: float) -> int:
    # SAPI5 Rate range is -10..10 (0 = normal)
    val = int(round((speed - 1.0) * 6))
    return max(-10, min(10, val))


async def _synthesize_edge_tts(
    text: str,
    voice_id: str,
    speed: float,
    output_mp3: Path,
) -> List[Dict[str, Any]]:
    import edge_tts

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice_id or "en-IN-PrabhatNeural",
        rate=_rate_from_speed(speed),
    )

    timings: List[Dict[str, Any]] = []
    with open(output_mp3, "wb") as f:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype in ("WordBoundary", "SentenceBoundary"):
                offset_sec = float(chunk.get("offset", 0)) / 10_000_000.0
                dur_sec = float(chunk.get("duration", 0)) / 10_000_000.0
                word_text = str(chunk.get("text", "")).strip()
                if word_text:
                    timings.append({
                        "text": word_text,
                        "start": round(offset_sec, 3),
                        "end": round(offset_sec + max(dur_sec, 0.08), 3),
                        "type": ctype,
                    })
    return timings


def _synthesize_windows_sapi(
    text: str,
    voice_id: str,
    speed: float,
    output_wav: Path,
    timings_out: Path,
) -> List[Dict[str, Any]]:
    """
    Fully offline Windows SAPI5 TTS using built-in System.Speech.
    Captures real word-level audio timestamps via SpeakProgress!
    """
    if os.name != "nt":
        raise RuntimeError("Windows SAPI TTS is only available on Windows.")

    text_file = output_wav.with_suffix(".txt")
    text_file.write_text(text, encoding="utf-8")

    ps_script = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.Rate = {_sapi_rate_from_speed(speed)}
$voiceName = '{voice_id.replace("'", "''")}'
if ($voiceName -and ($synth.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Name -eq $voiceName }})) {{
    $synth.SelectVoice($voiceName)
}}
$script:events = New-Object System.Collections.ArrayList
$null = Register-ObjectEvent -InputObject $synth -EventName SpeakProgress -Action {{
    $null = $script:events.Add(@{{
        text = $EventArgs.Text
        start = [Math]::Round($EventArgs.AudioPosition.TotalSeconds, 3)
        type = 'WordBoundary'
    }})
}}
$synth.SetOutputToWaveFile('{str(output_wav).replace("'", "''")}')
$content = Get-Content -Raw -Encoding UTF8 -Path '{str(text_file).replace("'", "''")}'
$synth.Speak($content)
$synth.SetOutputToNull()
$synth.Dispose()
$script:events | ConvertTo-Json -Compress | Set-Content -Encoding UTF8 -Path '{str(timings_out).replace("'", "''")}'
"""
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0 or not output_wav.exists() or output_wav.stat().st_size == 0:
            raise RuntimeError(f"Windows SAPI TTS failed: {proc.stderr[-500:]}")
    finally:
        text_file.unlink(missing_ok=True)

    raw_timings: List[Dict[str, Any]] = []
    if timings_out.exists():
        try:
            loaded = json.loads(timings_out.read_text(encoding="utf-8-sig") or "[]")
            if isinstance(loaded, dict):
                loaded = [loaded]
            if isinstance(loaded, list):
                raw_timings = loaded
        except Exception:
            raw_timings = []

    dur = probe_media_duration(output_wav) or 0.0
    timings: List[Dict[str, Any]] = []
    for i, ev in enumerate(raw_timings):
        st = float(ev.get("start", 0.0))
        next_st = float(raw_timings[i + 1]["start"]) if i + 1 < len(raw_timings) else dur
        en = max(st + 0.08, min(next_st, st + 1.2))
        txt = str(ev.get("text", "")).strip()
        if txt:
            timings.append({
                "text": txt,
                "start": round(st, 3),
                "end": round(en, 3),
                "type": "WordBoundary",
            })
    return timings


def normalize_audio_to_wav(input_path: Path, output_wav: Path) -> None:
    """Normalize loudness and resample to 48kHz stereo WAV for clean FFmpeg mixing."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not found. Install FFmpeg or imageio-ffmpeg.")
    cmd = [
        ffmpeg, "-y",
        "-i", str(input_path),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-ar", "48000",
        "-ac", "2",
        str(output_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"Audio normalization failed: {proc.stderr[-500:]}")


def generate_voiceover(
    text: str,
    output_dir: Path,
    base_name: str,
    provider: str = "windows_sapi",
    voice_id: str = "Microsoft David Desktop",
    speed: float = 1.0,
) -> Dict[str, Any]:
    """Generate normalized WAV voiceover + word timing metadata JSON."""
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_mp3 = output_dir / f"{base_name}_raw.mp3"
    raw_wav = output_dir / f"{base_name}_raw.wav"
    norm_wav = output_dir / f"{base_name}.wav"
    timings_path = output_dir / f"{base_name}_timings.json"

    timings: List[Dict[str, Any]] = []
    used_provider = provider
    used_voice = voice_id

    if provider == "piper":
        piper_exe = find_piper()
        if not piper_exe:
            raise RuntimeError("Piper TTS binary is not installed in PATH. Use windows_sapi, edge_tts, or manual audio import.")
        proc = subprocess.run(
            [piper_exe, "--model", voice_id, "--output_file", str(raw_wav)],
            input=text,
            text=True,
            capture_output=True,
            timeout=120,
        )
        if proc.returncode != 0 or not raw_wav.exists():
            raise RuntimeError(f"Piper TTS failed: {proc.stderr[-400:]}")
        normalize_audio_to_wav(raw_wav, norm_wav)
        raw_wav.unlink(missing_ok=True)
    elif provider == "edge_tts":
        try:
            timings = asyncio.run(_synthesize_edge_tts(text, voice_id, speed, raw_mp3))
            if not raw_mp3.exists() or raw_mp3.stat().st_size == 0:
                raise RuntimeError("edge-tts returned empty audio.")
            normalize_audio_to_wav(raw_mp3, norm_wav)
            raw_mp3.unlink(missing_ok=True)
        except Exception as edge_err:
            # Graceful local-first fallback to built-in Windows offline TTS
            raw_mp3.unlink(missing_ok=True)
            if os.name != "nt":
                raise RuntimeError(f"edge-tts failed: {edge_err}")
            used_provider = "windows_sapi"
            used_voice = "Microsoft David Desktop"
            timings = _synthesize_windows_sapi(text, used_voice, speed, raw_wav, timings_path)
            normalize_audio_to_wav(raw_wav, norm_wav)
            raw_wav.unlink(missing_ok=True)
    elif provider == "windows_sapi":
        timings = _synthesize_windows_sapi(text, voice_id, speed, raw_wav, timings_path)
        normalize_audio_to_wav(raw_wav, norm_wav)
        raw_wav.unlink(missing_ok=True)
    else:
        raise RuntimeError(f"Unsupported TTS provider '{provider}' for automatic generation. Use manual audio upload.")

    duration = probe_media_duration(norm_wav) or 0.0
    timings_path.write_text(json.dumps(timings, indent=2), encoding="utf-8")

    return {
        "provider": used_provider,
        "voice_id": used_voice,
        "audio_path": str(norm_wav),
        "timings_path": str(timings_path),
        "word_count": len(timings),
        "duration_sec": duration,
        "timings": timings,
    }
