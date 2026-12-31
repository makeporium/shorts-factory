import re
from typing import Dict, Any, List, Set


def _tokens(text: str) -> Set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", (text or "").lower()))


def score_candidate(
    candidate: Dict[str, Any],
    scene_description: str,
    keywords: List[str],
    target_duration_sec: float = 5.0,
    usage_counts: Dict[str, int] | None = None,
) -> Dict[str, Any]:
    """Compute a 0–100 relevance score for a stock footage candidate."""
    title_toks = _tokens(candidate.get("title", ""))
    desc_toks = _tokens(scene_description)
    kw_toks = set(k.lower() for k in (keywords or []) if len(k) >= 2)

    score = 0.0
    reasons: List[str] = []

    # Keyword similarity (up to 40 pts)
    if kw_toks:
        overlap = len(title_toks & kw_toks)
        kw_score = min(40.0, (overlap / max(1, len(kw_toks))) * 40.0)
        score += kw_score
        if overlap:
            reasons.append(f"{overlap} keyword match(es)")

    # Scene description similarity (up to 20 pts)
    if desc_toks:
        d_overlap = len(title_toks & desc_toks)
        score += min(20.0, d_overlap * 4.0)

    # Orientation preference: portrait 9:16 fits Shorts best (up to 15 pts)
    orient = candidate.get("orientation", "unknown")
    if orient == "portrait":
        score += 15.0
        reasons.append("portrait 9:16 friendly")
    elif orient == "square":
        score += 8.0
    elif orient == "landscape":
        score += 4.0

    # Resolution (up to 15 pts)
    h = candidate.get("height") or 0
    if h >= 1080:
        score += 15.0
    elif h >= 720:
        score += 10.0
    elif h >= 480:
        score += 5.0

    # Duration fit for video clips (up to 10 pts)
    if candidate.get("media_type") == "video":
        dur = candidate.get("duration_sec") or 0
        if dur >= target_duration_sec:
            score += 10.0
        elif dur >= 2.0:
            score += 5.0
    else:
        score += 7.0  # images can hold any scene duration cleanly

    # Reuse penalty
    ext_id = candidate.get("external_id") or candidate.get("source_url") or ""
    uses = (usage_counts or {}).get(ext_id, 0)
    if uses > 0:
        penalty = min(30.0, uses * 10.0)
        score = max(0.0, score - penalty)
        reasons.append(f"reuse penalty (-{int(penalty)})")

    final = round(min(100.0, score), 1)
    warning = "Low relevance match — consider manual upload or editorial card." if final < 35 else None
    return {
        "relevance_score": final,
        "match_reasons": reasons,
        "warning": warning,
    }


def rank_candidates(
    candidates: List[Dict[str, Any]],
    scene_description: str,
    keywords: List[str],
    target_duration_sec: float = 5.0,
    usage_counts: Dict[str, int] | None = None,
) -> List[Dict[str, Any]]:
    ranked = []
    for c in candidates:
        meta = score_candidate(c, scene_description, keywords, target_duration_sec, usage_counts)
        ranked.append({**c, **meta})
    ranked.sort(key=lambda x: x["relevance_score"], reverse=True)
    return ranked
