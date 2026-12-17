"""Universal priority ranking + global preference learning.

One engine for every platform. Teach it once ("I don't like this type of content
anywhere") and it applies to X, Reddit, YouTube, Instagram, Facebook and LinkedIn.

    R       = 0.30*T + 0.25*U + 0.20*Q + 0.15*N + 0.10*F
    R_final = max(0, R - P)

T topic relevance, U user-preference match, Q quality, N novelty, F freshness,
P penalty from matching negative rules. All in [0, 1].
"""
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.models import ContentItem, PreferenceRule

WEIGHTS = {"T": 0.30, "U": 0.25, "Q": 0.20, "N": 0.15, "F": 0.10}
LOW_VALUE_CATEGORIES = {"motivational", "promotional"}
FRESHNESS_HALF_LIFE_HOURS = 24.0

# Learning strengths
IMPLICIT_FIRST = 0.15      # one dislike: small nudge down
IMPLICIT_STEP = 0.10       # each repeat dislike adds this
IMPLICIT_MAX = 0.60
EXPLICIT_GLOBAL = 0.35     # "anywhere" = immediate rule -> sinks to P4 (bottom); repeats hide it
POSITIVE_FIRST = 0.10
POSITIVE_STEP = 0.05
POSITIVE_MAX = 0.40


@dataclass
class Ranked:
    score: float
    priority: str
    why: list[str] = field(default_factory=list)


def _topic_relevance(item: ContentItem, interests: list[str]) -> tuple[float, list[str]]:
    text = f"{item.title or ''} {item.original_text}".lower()
    matched = [i for i in interests if i and i in text]
    return min(1.0, len(matched) / 2), matched


def _quality(item: ContentItem) -> float:
    n = len(item.original_text)
    q = 0.3 if n < 40 else 0.6 if n < 120 else 0.8
    if item.category in LOW_VALUE_CATEGORIES:
        q -= 0.3
    return max(0.0, min(1.0, q))


def _freshness(item: ContentItem, now: datetime) -> float:
    ts = item.published_at or item.collected_at
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    hours = max(0.0, (now - ts).total_seconds() / 3600)
    return math.pow(0.5, hours / FRESHNESS_HALF_LIFE_HOURS)


def rule_matches(rule: PreferenceRule, item: ContentItem) -> bool:
    t = rule.target or {}
    if rule.scope == "single_item":
        return t.get("content_id") == item.id
    if rule.scope == "source":
        return t.get("author") == item.author and t.get("platform") == item.platform
    if rule.scope == "platform":
        return t.get("category") == item.category and t.get("platform") == item.platform
    if rule.scope == "global":
        return t.get("category") == item.category
    return False


def to_priority(score: float) -> str:
    if score >= 0.60:
        return "P1"
    if score >= 0.40:
        return "P2"
    if score >= 0.20:
        return "P3"
    if score > 0.05:
        return "P4"
    return "SUPPRESSED"


def rank(item: ContentItem, rules: list[PreferenceRule], interests: list[str],
         now: datetime | None = None) -> Ranked:
    now = now or datetime.now(timezone.utc)
    why: list[str] = []

    T, matched = _topic_relevance(item, interests)
    if matched:
        why.append(f"Matches your interests: {', '.join(matched)}.")

    active = [r for r in rules if r.active and rule_matches(r, item)]
    positive = sum(r.strength for r in active if r.sentiment == "positive")
    U = min(1.0, 0.5 + positive)
    if positive:
        why.append(f"You've liked or saved similar {item.category} content before.")

    Q = _quality(item)
    N = 0.0 if item.is_duplicate else 1.0
    if item.is_duplicate:
        why.append("Repeat of something you've already got.")
    F = _freshness(item, now)

    R = WEIGHTS["T"] * T + WEIGHTS["U"] * U + WEIGHTS["Q"] * Q + WEIGHTS["N"] * N + WEIGHTS["F"] * F

    P = 0.0
    for r in (r for r in active if r.sentiment == "negative"):
        P += r.strength
        if r.scope == "single_item":
            why.append("You hid this particular post.")
        elif r.scope == "source":
            why.append(f"You don't want content from {item.author} on {item.platform}.")
        elif r.scope == "platform":
            why.append(f"You don't like {item.category} content on {item.platform}.")
        else:
            label = "explicit" if r.explicit else "learned"
            why.append(f"Your {label} global preference against {item.category} content "
                       f"(applies on every platform).")
    P = min(1.0, P)

    # Contextual exception: a strongly relevant post (e.g. a career win with a
    # motivational caption) shouldn't be buried by a category-level rule.
    category_penalty = any(r.scope in ("global", "platform") and r.sentiment == "negative" for r in active)
    hidden_item = any(r.scope == "single_item" and r.sentiment == "negative" for r in active)
    if category_penalty and not hidden_item and T >= 0.5:
        P *= 0.5
        why.append("Penalty halved: the post still contains information you care about.")

    final = max(0.0, R - P)
    pr = to_priority(final)
    if not why:
        why.append("Ranked on freshness and general quality; no strong signals either way.")
    return Ranked(score=round(final, 4), priority=pr, why=why)


def apply_feedback(existing: PreferenceRule | None, sentiment: str, scope: str) -> float:
    """Return the new strength for a rule after one more piece of feedback."""
    if scope == "single_item":
        return 1.0 if sentiment == "negative" else POSITIVE_MAX
    if sentiment == "positive":
        return POSITIVE_FIRST if existing is None else min(POSITIVE_MAX, existing.strength + POSITIVE_STEP)
    if scope == "global":
        # Explicit "anywhere" choice: strong at once, still grows with repeats.
        base = EXPLICIT_GLOBAL if existing is None else existing.strength + IMPLICIT_STEP
        return min(0.9, base)
    return IMPLICIT_FIRST if existing is None else min(IMPLICIT_MAX, existing.strength + IMPLICIT_STEP)
