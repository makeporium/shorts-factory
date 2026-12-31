import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional


def _hex_to_ass_bgr(hex_color: str, alpha: str = "00") -> str:
    """Convert #RRGGBB to ASS &HAABBGGRR format."""
    c = (hex_color or "#FFFFFF").lstrip("#")
    if len(c) != 6:
        c = "FFFFFF"
    r, g, b = c[0:2], c[2:4], c[4:6]
    return f"&H{alpha}{b}{g}{r}".upper()


def _format_ass_time(seconds: float) -> str:
    s = max(0.0, seconds)
    hours = int(s // 3600)
    mins = int((s % 3600) // 60)
    secs = s % 60
    return f"{hours}:{mins:02d}:{secs:05.2f}"


def _format_srt_time(seconds: float) -> str:
    s = max(0.0, seconds)
    hours = int(s // 3600)
    mins = int((s % 3600) // 60)
    secs = int(s % 60)
    ms = int(round((s - int(s)) * 1000))
    if ms >= 1000:
        ms = 999
    return f"{hours:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def build_phrase_cues(
    timings: List[Dict[str, Any]],
    fallback_text: str = "",
    total_duration_sec: float = 0.0,
    words_per_cue: int = 4,
) -> List[Dict[str, Any]]:
    """Group word-level TTS timestamps into readable Shorts caption phrases."""
    word_items = [t for t in (timings or []) if t.get("type") in ("WordBoundary", None) and str(t.get("text", "")).strip()]

    if word_items:
        cues: List[Dict[str, Any]] = []
        buf: List[Dict[str, Any]] = []
        for item in word_items:
            buf.append(item)
            txt = str(item["text"])
            ends_sentence = txt.endswith((".", "!", "?", ","))
            if len(buf) >= words_per_cue or (ends_sentence and len(buf) >= 2):
                cues.append({
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                    "text": " ".join(str(w["text"]) for w in buf),
                    "words": buf,
                })
                buf = []
        if buf:
            cues.append({
                "start": buf[0]["start"],
                "end": buf[-1]["end"],
                "text": " ".join(str(w["text"]) for w in buf),
                "words": buf,
            })
        return cues

    # Fallback: weight phrase durations by character count (better than equal chunks)
    words = re.findall(r"\S+", fallback_text or "")
    if not words or total_duration_sec <= 0:
        return []
    total_chars = sum(len(w) for w in words) or 1
    cues = []
    cursor = 0.0
    for i in range(0, len(words), words_per_cue):
        group = words[i : i + words_per_cue]
        share = sum(len(w) for w in group) / total_chars
        dur = max(0.6, total_duration_sec * share)
        end = min(total_duration_sec, cursor + dur)
        cues.append({
            "start": round(cursor, 3),
            "end": round(end, 3),
            "text": " ".join(group),
            "words": [],
        })
        cursor = end
    return cues


def _escape_ass(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def write_ass_captions(
    cues: List[Dict[str, Any]],
    output_ass: Path,
    style_config: Optional[Dict[str, Any]] = None,
) -> Path:
    """Write a styled 1080x1920 ASS subtitle file with Shorts-safe margins."""
    cfg = style_config or {}
    font_family = cfg.get("font_family", "Arial")
    # Windows libass always has Arial/Segoe UI; fall back safely if webfont isn't installed
    font_name = "Arial" if font_family in ("Inter", "Space Grotesk", "Plus Jakarta Sans", "DM Sans") else "Georgia"
    font_size = int(cfg.get("font_size", 58))
    primary = _hex_to_ass_bgr(cfg.get("primary_color", "#FFFFFF"))
    highlight = _hex_to_ass_bgr(cfg.get("highlight_color", "#F59E0B"))
    outline = _hex_to_ass_bgr(cfg.get("outline_color", "#000000"))
    outline_w = int(cfg.get("outline_width", 4))
    bg_box = bool(cfg.get("background_box", False))
    border_style = 3 if bg_box else 1
    back_color = _hex_to_ass_bgr("#0C0D10", "55" if bg_box else "80")
    margin_v = int(cfg.get("safe_margin_bottom", 290))
    animation = cfg.get("animation", "fade_in")

    header = f"""[Script Info]
Title: Shorts Factory Captions
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{primary},{highlight},{outline},{back_color},1,0,0,0,100,100,0.5,0,{border_style},{outline_w},2,2,90,90,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for cue in cues:
        start = _format_ass_time(float(cue["start"]))
        end = _format_ass_time(float(cue["end"]))
        text = _escape_ass(str(cue["text"]).upper() if font_size >= 56 else str(cue["text"]))

        # Highlight numbers/years/key words with accent color
        if animation in ("word_highlight", "pop", "fade_in"):
            text = re.sub(
                r"\b(\d+(?:[.,]\d+)?%?|AMUL|INDIA|GUJARAT|COOPERATIVE|BILLION|MILLION|1946|1970|ANAND|KURIEN)\b",
                lambda m: f"{{\\c{highlight}}}{m.group(1)}{{\\c{primary}}}",
                text,
                flags=re.IGNORECASE,
            )

        fx = "{\\fad(90,90)}" if animation in ("fade_in", "word_highlight") else ""
        if animation == "pop":
            fx = "{\\fscx92\\fscy92\\t(0,90,\\fscx100\\fscy100)}"
        lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{fx}{text}\n")

    output_ass.parent.mkdir(parents=True, exist_ok=True)
    output_ass.write_text("".join(lines), encoding="utf-8")
    return output_ass


def write_srt_captions(cues: List[Dict[str, Any]], output_srt: Path) -> Path:
    parts = []
    for i, cue in enumerate(cues, start=1):
        parts.append(
            f"{i}\n{_format_srt_time(cue['start'])} --> {_format_srt_time(cue['end'])}\n{cue['text']}\n"
        )
    output_srt.parent.mkdir(parents=True, exist_ok=True)
    output_srt.write_text("\n".join(parts), encoding="utf-8")
    return output_srt


def save_captions_bundle(
    cues: List[Dict[str, Any]],
    output_dir: Path,
    base_name: str,
    style_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    json_path = output_dir / f"{base_name}_captions.json"
    ass_path = output_dir / f"{base_name}_captions.ass"
    srt_path = output_dir / f"{base_name}_captions.srt"

    json_path.write_text(json.dumps(cues, indent=2), encoding="utf-8")
    write_ass_captions(cues, ass_path, style_config=style_config)
    write_srt_captions(cues, srt_path)

    return {
        "json_path": str(json_path),
        "ass_path": str(ass_path),
        "srt_path": str(srt_path),
    }
