from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Platform = Literal["x", "reddit", "youtube", "instagram", "facebook", "linkedin", "whatsapp", "web"]
Scope = Literal["global", "platform", "source", "single_item"]


class ContentIn(BaseModel):
    """What the extension (or a connector) sends to ExInfo."""

    platform: Platform = "web"
    source_url: str | None = None
    author: str | None = None
    content_type: str = Field(default="post", max_length=32)
    title: str | None = Field(default=None, max_length=500)
    text: str = Field(min_length=1, max_length=50_000)
    published_at: datetime | None = None
    external_id: str | None = Field(default=None, max_length=255)  # platform's own post id


class SourceIn(BaseModel):
    platform: Literal["reddit", "youtube", "web"]
    kind: Literal["subreddit", "channel", "search", "rss"]
    value: str = Field(min_length=1, max_length=500)
    label: str | None = Field(default=None, max_length=255)


class SourceOut(BaseModel):
    id: str
    platform: str
    kind: str
    value: str
    label: str | None
    active: bool
    last_synced_at: datetime | None
    last_error: str | None
    last_added: int
    ready: bool          # credentials present for this kind?
    needs: str | None    # what's missing, in plain words


class FeedItem(BaseModel):
    id: str
    platform: str
    source_url: str | None
    author: str | None
    title: str | None
    summary: str
    category: str
    published_at: datetime | None
    collected_at: datetime
    saved: bool
    is_mock: bool
    score: float
    priority: str  # P1..P4 or SUPPRESSED
    why: list[str]  # "Why this ranking?" explanation


class FeedbackIn(BaseModel):
    feedback_type: Literal["like", "dislike"]
    scope: Scope = "single_item"


class RuleOut(BaseModel):
    id: str
    scope: str
    target: dict
    sentiment: str
    strength: float
    hits: int
    explicit: bool
    active: bool
