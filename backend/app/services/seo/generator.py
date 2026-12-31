from typing import Dict, Any, List
from app.services.scripting.planner import extract_keywords


def generate_seo_metadata(
    topic_title: str,
    script_text: str,
    channel_name: str,
    channel_seo: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    seo = channel_seo or {}
    category = seo.get("category", "Education")
    default_tags: List[str] = list(seo.get("default_hashtags", ["#Shorts", "#Documentary"]))

    keywords = extract_keywords(script_text, topic_title=topic_title, limit=8)
    clean_title = topic_title.strip().rstrip("?")

    title_options = [
        clean_title,
        f"The Real Story: {clean_title}",
        f"{clean_title} (Explained in 60s)",
    ]
    recommended_title = title_options[0]

    # Grounded summary built strictly from the script opening sentence
    first_line = (script_text or "").strip().split("\n")[0].strip()
    if len(first_line) > 220:
        first_line = first_line[:217].rsplit(" ", 1)[0] + "…"

    topic_tags = [f"#{k.title().replace('-', '')}" for k in keywords[:3]]
    hashtags: List[str] = []
    for tag in topic_tags + default_tags:
        if tag.lower() not in {h.lower() for h in hashtags}:
            hashtags.append(tag)
    hashtags = hashtags[:6]

    description = (
        f"{first_line}\n\n"
        f"A concise documentary Short from {channel_name}.\n\n"
        f"{' '.join(hashtags)}"
    ).strip()

    cover_words = clean_title.split()[:4]
    cover_text = " ".join(cover_words).upper()

    return {
        "title_options": title_options,
        "recommended_title": recommended_title,
        "description": description,
        "hashtags": hashtags,
        "search_keywords": keywords,
        "category": category,
        "pinned_comment": f"Which part of '{clean_title}' surprised you most? Let us know below.",
        "cover_text": cover_text,
    }
