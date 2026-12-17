"""Database models.

MVP is single-user. user_id columns exist so multi-user can be added without migrations
reshaping every table.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ContentItem(Base):
    """One piece of information from any platform, in the unified schema."""

    __tablename__ = "content_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), default="local")
    platform: Mapped[str] = mapped_column(String(32))  # x, reddit, youtube, instagram, facebook, linkedin, web
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    source_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    author: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_type: Mapped[str] = mapped_column(String(32), default="post")
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_text: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="other")
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    saved: Mapped[bool] = mapped_column(Boolean, default=False)


class Source(Base):
    """Something ExInfo pulls from: a subreddit, a YouTube channel/topic, an RSS feed."""

    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), default="local")
    platform: Mapped[str] = mapped_column(String(32))  # reddit | youtube | web
    kind: Mapped[str] = mapped_column(String(32))      # subreddit | channel | search | rss
    value: Mapped[str] = mapped_column(Text)            # "MachineLearning", channel id, query, feed URL
    label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_added: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PreferenceRule(Base):
    """A learned or explicit preference. Applied across every platform unless scoped."""

    __tablename__ = "preference_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), default="local")
    # global = this category anywhere; platform = this category on one platform;
    # source = one author; single_item = one post
    scope: Mapped[str] = mapped_column(String(32))
    target: Mapped[dict] = mapped_column(JSON)  # e.g. {"category": "motivational"} or {"author": "x"}
    sentiment: Mapped[str] = mapped_column(String(16))  # negative | positive
    strength: Mapped[float] = mapped_column(Float, default=0.2)
    hits: Mapped[int] = mapped_column(default=1)
    explicit: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Feedback(Base):
    """Raw feedback log, kept so preferences can be audited, undone or rebuilt."""

    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), default="local")
    content_id: Mapped[str] = mapped_column(ForeignKey("content_items.id", ondelete="CASCADE"))
    feedback_type: Mapped[str] = mapped_column(String(16))  # like | dislike
    scope: Mapped[str] = mapped_column(String(32))
    rule_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
