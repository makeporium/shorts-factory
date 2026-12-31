from pathlib import Path
from typing import List, Dict, Any, Optional
import re
from pydantic import BaseModel, Field

AVG_WORDS_PER_MINUTE = 145.0


class PlannedScene(BaseModel):
    scene_number: int = Field(ge=1)
    narration_text: str = Field(min_length=1)
    visual_description: str
    search_keywords: List[str] = Field(default_factory=list)
    footage_category: str = "documentary"
    estimated_duration_sec: float = Field(ge=1.5, le=20.0)
    transition_type: str = "cross_dissolve"
    caption_text: str = ""
    graphics_instructions: Dict[str, Any] = Field(default_factory=dict)


class ScenePlan(BaseModel):
    total_estimated_duration_sec: float
    scenes: List[PlannedScene]


TRANSITION_BY_STYLE: Dict[str, List[str]] = {
    "cinematic_documentary": ["fade", "cross_dissolve", "cut", "cross_dissolve", "fade"],
    "fast_paced_explainer": ["cut", "slide", "zoom", "cut", "slide"],
    "minimal_educational": ["fade", "cross_dissolve", "fade", "cross_dissolve"],
    "data_driven": ["cross_dissolve", "cut", "slide", "cross_dissolve"],
    "historical": ["fade", "cross_dissolve", "fade", "cross_dissolve"],
}

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "into", "their", "about",
    "would", "could", "should", "when", "where", "what", "which", "while", "there",
    "have", "has", "had", "were", "was", "are", "is", "in", "on", "at", "to", "of",
    "a", "an", "as", "by", "it", "its", "or", "be", "but", "not", "they", "them",
    "how", "why", "who", "also", "then", "than", "more", "most", "very", "just",
    "over", "under", "after", "before", "because", "through", "between", "every",
    "become", "became", "made", "make", "like", "today", "even", "now", "one",
}


def assemble_full_text(
    hook: str = "",
    introduction: str = "",
    main_explanation: str = "",
    supporting_facts: str = "",
    conclusion: str = "",
    cta: str = "",
) -> str:
    parts = [p.strip() for p in [hook, introduction, main_explanation, supporting_facts, conclusion, cta] if p and p.strip()]
    return "\n\n".join(parts)


def build_video_prompt(narration_text: str, visual_description: str = "", category: str = "documentary") -> str:
    """Build a crisp 9:16 video generation prompt ready to paste into Google Flow / Veo / Kling."""
    focus = (visual_description or narration_text or "").strip()
    if ":" in focus and len(focus.split(":")[0]) < 24:
        focus = focus.split(":", 1)[1].strip()
    return (
        f"Vertical 9:16 cinematic 3D {category} explainer shot, photorealistic PBR materials, "
        f"clean natural daylight reflections, subtle smooth camera push-in, sharp focus, no text overlays, "
        f"no watermark: {focus}"
    )


def estimate_words_and_duration(text: str) -> Dict[str, Any]:
    words = re.findall(r"[A-Za-z0-9'\-]+", text or "")
    count = len(words)
    est_sec = round(max(1.0, (count / AVG_WORDS_PER_MINUTE) * 60.0), 1) if count else 0.0
    return {"word_count": count, "estimated_duration_sec": est_sec}


def extract_keywords(text: str, topic_title: str = "", limit: int = 5) -> List[str]:
    combined = f"{topic_title} {text}"
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", combined.lower())
    seen = set()
    keywords: List[str] = []
    for tok in tokens:
        if tok in STOPWORDS or tok in seen:
            continue
        seen.add(tok)
        keywords.append(tok)
        if len(keywords) >= limit:
            break
    return keywords or ["documentary", "editorial"]


def _split_into_sentences(text: str) -> List[str]:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    raw = re.split(r"(?<=[.!?])\s+", cleaned)
    return [s.strip() for s in raw if s.strip()]


def _extract_stat_badge(text: str) -> Optional[str]:
    """Pull a prominent year, currency, or number for subtle editorial stat callouts."""
    match = re.search(r"\b(19\d{2}|20\d{2}|\d+(?:\.\d+)?\s*(?:million|billion|lakh|crore|%|km|kg))\b", text, re.I)
    if match:
        return match.group(1).upper()
    return None


def plan_scenes_from_script(
    sections: Dict[str, str],
    topic_title: str,
    editing_style: str = "cinematic_documentary",
    channel_category: str = "documentary",
) -> ScenePlan:
    ordered_sections = [
        ("hook", "Opening Hook"),
        ("introduction", "Context & Setup"),
        ("main_explanation", "Core Story"),
        ("supporting_facts", "Key Facts"),
        ("conclusion", "Takeaway"),
        ("cta", "Closing"),
    ]

    transitions = TRANSITION_BY_STYLE.get(editing_style, TRANSITION_BY_STYLE["cinematic_documentary"])
    scenes: List[PlannedScene] = []
    idx = 1

    for key, label in ordered_sections:
        content = (sections.get(key) or "").strip()
        if not content:
            continue

        sentences = _split_into_sentences(content)
        # Group very short adjacent sentences so scenes feel paced naturally (4–8s each)
        chunks: List[str] = []
        buf = ""
        for sent in sentences:
            if buf and len((buf + " " + sent).split()) <= 20:
                buf = f"{buf} {sent}"
            else:
                if buf:
                    chunks.append(buf)
                buf = sent
        if buf:
            chunks.append(buf)

        for chunk in chunks:
            est = estimate_words_and_duration(chunk)["estimated_duration_sec"]
            est = max(3.0, min(10.0, est))
            kws = extract_keywords(chunk, topic_title=topic_title, limit=5)
            stat = _extract_stat_badge(chunk)
            trans = transitions[(idx - 1) % len(transitions)]

            headline = " ".join(chunk.split()[:6]).rstrip(".,;:")
            if len(chunk.split()) > 6:
                headline += "…"

            scenes.append(
                PlannedScene(
                    scene_number=idx,
                    narration_text=chunk,
                    visual_description=f"{label}: {channel_category} visual illustrating — {chunk[:110]}",
                    search_keywords=kws,
                    footage_category=channel_category.lower().replace(" ", "_"),
                    estimated_duration_sec=est,
                    transition_type=trans,
                    caption_text=chunk,
                    graphics_instructions={
                        "card_label": label.upper(),
                        "headline": stat or headline.upper(),
                        "subtext": chunk if len(chunk) <= 135 else chunk[:132] + "…",
                        "stat_badge": stat,
                        "section": key,
                    },
                )
            )
            idx += 1

    total = round(sum(s.estimated_duration_sec for s in scenes), 1)
    return ScenePlan(total_estimated_duration_sec=total, scenes=scenes)


def parse_pasted_script(raw_text: str) -> Dict[str, str]:
    """Parse a pasted script (e.g. from ChatGPT) into structured sections when headers exist."""
    text = (raw_text or "").strip()
    if not text:
        return {}

    patterns = {
        "hook": r"(?:^|\n)(?:\*\*|#+\s*)?(hook|opening)\s*[:\*]*\s*\n?",
        "introduction": r"(?:^|\n)(?:\*\*|#+\s*)?(introduction|intro|setup)\s*[:\*]*\s*\n?",
        "main_explanation": r"(?:^|\n)(?:\*\*|#+\s*)?(main\s+explanation|story|body|main)\s*[:\*]*\s*\n?",
        "supporting_facts": r"(?:^|\n)(?:\*\*|#+\s*)?(supporting\s+facts|facts|data|evidence)\s*[:\*]*\s*\n?",
        "conclusion": r"(?:^|\n)(?:\*\*|#+\s*)?(conclusion|takeaway|ending)\s*[:\*]*\s*\n?",
        "cta": r"(?:^|\n)(?:\*\*|#+\s*)?(call\s+to\s+action|cta|outro)\s*[:\*]*\s*\n?",
    }

    hits = []
    for section, pat in patterns.items():
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            hits.append((m.start(), m.end(), section))

    if not hits:
        # Clean paragraph split fallback
        paras = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
        return {
            "hook": paras[0] if len(paras) > 0 else "",
            "introduction": paras[1] if len(paras) > 1 else "",
            "main_explanation": "\n\n".join(paras[2:-1]) if len(paras) > 3 else (paras[2] if len(paras) > 2 else ""),
            "supporting_facts": "",
            "conclusion": paras[-1] if len(paras) > 3 else "",
            "cta": "",
        }

    hits.sort(key=lambda x: x[0])
    result: Dict[str, str] = {k: "" for k in patterns}
    for i, (_, content_start, section) in enumerate(hits):
        content_end = hits[i + 1][0] if i + 1 < len(hits) else len(text)
        result[section] = text[content_start:content_end].strip()
    return result
