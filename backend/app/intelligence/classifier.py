"""Text processing: category classification, summary and dedupe hash.

MVP uses fast keyword rules so ExInfo works with no AI key. Phase 5 swaps classify()
and summarize() for LLM calls with structured output; the function signatures stay the
same so nothing else changes.

Collected text is untrusted data. Nothing here ever executes or follows it.
"""
import hashlib
import re

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "career": ["internship", "intern ", "hiring", "job opening", "apply now", "vacancy", "placement",
               "recruit", "career", "position open"],
    "competition": ["hackathon", "competition", "contest", "challenge", "register before", "prize"],
    "ai_tech": ["ai ", "a.i.", "llm", "machine learning", "neural", "model", "gpu", "agent",
                "5g", "wireless", "software", "open-source", "open source", "research paper"],
    "travel": ["trip", "travel", "vacation", "beach", "goa", "manali", "flight", "itinerary"],
    "gaming": ["game", "gaming", "esports", "tournament", "valorant", "bgmi", "fps", "playstation"],
    "entertainment": ["movie", "trailer", "song", "album", "celebrity", "series", "netflix", "concert"],
    "motivational": ["believe in yourself", "never give up", "hustle", "grind", "success is",
                     "motivation", "dream big", "mindset", "rise and shine", "you got this"],
    "promotional": ["use code", "discount", "% off", "buy now", "limited offer", "sponsored",
                    "link in bio", "giveaway", "sale"],
}

# Checked in order; earlier categories win ties so useful content isn't mislabelled as fluff.
PRIORITY_ORDER = ["career", "competition", "ai_tech", "travel", "gaming", "entertainment",
                  "promotional", "motivational"]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def classify(text: str) -> str:
    low = f" {normalize(text).lower()} "
    scores = {c: sum(low.count(k) for k in kws) for c, kws in CATEGORY_KEYWORDS.items()}
    best = max(scores.values())
    if best == 0:
        return "other"
    for c in PRIORITY_ORDER:
        if scores[c] == best:
            return c
    return "other"


def summarize(text: str, max_chars: int = 220) -> str:
    """Extractive summary: first sentence(s) up to max_chars. Never invents content."""
    clean = normalize(text)
    if len(clean) <= max_chars:
        return clean
    sentences = re.split(r"(?<=[.!?])\s+", clean)
    out = ""
    for s in sentences:
        if len(out) + len(s) + 1 > max_chars:
            break
        out = f"{out} {s}".strip()
    return out or clean[: max_chars - 1].rstrip() + "…"


def content_hash(text: str) -> str:
    """Hash of normalized text; equal hashes = duplicate/repost."""
    key = re.sub(r"[^a-z0-9 ]", "", normalize(text).lower())
    return hashlib.sha256(key.encode()).hexdigest()
