from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.intelligence.classifier import classify, content_hash, summarize
from app.intelligence.ranker import apply_feedback, rank
from app.memory import auto_file
from app.models import ContentItem, Feedback, MemoryFolder, PreferenceRule
from app.schemas import ContentIn, FeedbackIn, FeedItem, RuleOut

router = APIRouter(prefix="/api")

PRIORITY_ORDER = {"P0": -1, "P1": 0, "P2": 1, "P3": 2, "P4": 3, "SUPPRESSED": 4}


def _interests() -> list[str]:
    return [i.strip().lower() for i in settings.interests.split(",") if i.strip()]


def _utc(dt: datetime | None) -> datetime | None:
    # SQLite returns naive datetimes; everything is stored in UTC.
    return dt.replace(tzinfo=timezone.utc) if dt and dt.tzinfo is None else dt


def folder_names(db: Session) -> dict[str, str]:
    return dict(db.execute(select(MemoryFolder.id, MemoryFolder.name)).all())


def to_feed_item(item: ContentItem, rules: list[PreferenceRule], folders: dict[str, str] | None = None) -> FeedItem:
    item.published_at, item.collected_at = _utc(item.published_at), _utc(item.collected_at)
    r = rank(item, rules, _interests())
    priority, why = r.priority, r.why
    if item.manual_priority:  # your choice always beats the algorithm
        priority = item.manual_priority
        why = [f"You set this to {item.manual_priority} yourself."] + why
    return FeedItem(
        id=item.id, platform=item.platform, source_url=item.source_url, author=item.author,
        title=item.title, summary=item.summary or summarize(item.original_text),
        category=item.category, published_at=item.published_at, collected_at=item.collected_at,
        saved=item.saved, is_mock=item.is_mock, content_type=item.content_type or "post",
        folder_id=item.folder_id, folder=(folders or {}).get(item.folder_id or ""),
        read=bool(item.read), manual_priority=item.manual_priority,
        details=item.details or None, ai=bool(item.enriched and item.details is not None),
        score=r.score, priority=priority, why=why,
    )




def ingest(db: Session, data: ContentIn, is_mock: bool = False, source_id: str | None = None,
           commit: bool = True) -> ContentItem | None:
    """Normalise, classify, dedupe and store one item. Returns None if already stored."""
    if data.external_id and db.scalar(select(ContentItem.id).where(
            ContentItem.platform == data.platform, ContentItem.external_id == data.external_id).limit(1)):
        return None
    full = f"{data.title or ''}\n{data.text}".strip()
    h = content_hash(data.text)
    dup = db.scalar(select(ContentItem.id).where(ContentItem.content_hash == h).limit(1))
    item = ContentItem(
        platform=data.platform, source_url=data.source_url, author=data.author,
        content_type=data.content_type, title=data.title, original_text=data.text,
        summary=summarize(data.text), category=classify(full), content_hash=h,
        published_at=data.published_at, is_mock=is_mock, is_duplicate=dup is not None,
        external_id=data.external_id, source_id=source_id,
    )
    auto_file(db, item)
    db.add(item)
    if commit:
        db.commit()
        db.refresh(item)
    else:
        db.flush()
    return item


@router.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}


@router.post("/content", response_model=FeedItem, status_code=201)
def create_content(data: ContentIn, db: Session = Depends(get_db)):
    """Used by the Chrome extension ('Send to ExInfo') and later by connectors."""
    item = ingest(db, data)
    if item is None:
        raise HTTPException(409, "Already in ExInfo")
    rules = list(db.scalars(select(PreferenceRule)))
    return to_feed_item(item, rules, folder_names(db))


@router.get("/feed", response_model=list[FeedItem])
def feed(
    db: Session = Depends(get_db),
    platform: str | None = None,
    category: str | None = None,
    saved: bool | None = None,
    folder_id: str | None = None,
    unread: bool | None = None,
    q: str | None = Query(default=None, max_length=200),
    include_suppressed: bool = False,
    limit: int = Query(default=100, le=500),
):
    """The unified, priority-sorted text feed across every platform."""
    stmt = select(ContentItem)
    if platform:
        stmt = stmt.where(ContentItem.platform == platform)
    if category:
        stmt = stmt.where(ContentItem.category == category)
    if saved is not None:
        stmt = stmt.where(ContentItem.saved == saved)
    if folder_id == "none":
        stmt = stmt.where(ContentItem.folder_id.is_(None))
    elif folder_id:
        stmt = stmt.where(ContentItem.folder_id == folder_id)
    if unread is not None:
        stmt = stmt.where(ContentItem.read.is_(not unread))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(ContentItem.original_text.ilike(like), ContentItem.title.ilike(like),
                              ContentItem.author.ilike(like)))
    items = list(db.scalars(stmt))
    rules = list(db.scalars(select(PreferenceRule)))
    names = folder_names(db)
    out = [to_feed_item(i, rules, names) for i in items]
    if not include_suppressed:
        out = [f for f in out if f.priority != "SUPPRESSED"]
    out.sort(key=lambda f: (PRIORITY_ORDER[f.priority], -f.score))
    return out[:limit]


@router.post("/content/{content_id}/save", response_model=FeedItem)
def toggle_save(content_id: str, db: Session = Depends(get_db)):
    item = db.get(ContentItem, content_id)
    if not item:
        raise HTTPException(404, "Content not found")
    item.saved = not item.saved
    db.commit()
    if item.saved:  # saving is a positive signal
        _record_feedback(db, item, FeedbackIn(feedback_type="like", scope="global"))
    rules = list(db.scalars(select(PreferenceRule)))
    return to_feed_item(item, rules, folder_names(db))


def _target_for(item: ContentItem, scope: str) -> dict:
    if scope == "single_item":
        return {"content_id": item.id}
    if scope == "source":
        return {"author": item.author, "platform": item.platform}
    if scope == "platform":
        return {"category": item.category, "platform": item.platform}
    return {"category": item.category}


def _record_feedback(db: Session, item: ContentItem, fb: FeedbackIn) -> PreferenceRule:
    sentiment = "positive" if fb.feedback_type == "like" else "negative"
    target = _target_for(item, fb.scope)
    existing = next(
        (r for r in db.scalars(select(PreferenceRule).where(
            PreferenceRule.scope == fb.scope, PreferenceRule.sentiment == sentiment))
         if r.target == target),
        None,
    )
    strength = apply_feedback(existing, sentiment, fb.scope)
    if existing:
        existing.strength, existing.hits, existing.active = strength, existing.hits + 1, True
        rule = existing
    else:
        rule = PreferenceRule(scope=fb.scope, target=target, sentiment=sentiment, strength=strength,
                              explicit=(fb.scope == "global" and sentiment == "negative"))
        db.add(rule)
        db.flush()
    db.add(Feedback(content_id=item.id, feedback_type=fb.feedback_type, scope=fb.scope, rule_id=rule.id))
    db.commit()
    return rule


@router.post("/content/{content_id}/feedback", response_model=RuleOut)
def give_feedback(content_id: str, fb: FeedbackIn, db: Session = Depends(get_db)):
    """'I don't like this' with a scope: global / platform / source / single_item."""
    item = db.get(ContentItem, content_id)
    if not item:
        raise HTTPException(404, "Content not found")
    if fb.scope == "source" and not item.author:
        raise HTTPException(400, "This item has no author, so a source rule can't be made")
    rule = _record_feedback(db, item, fb)
    return RuleOut.model_validate(rule, from_attributes=True)


@router.get("/preferences", response_model=list[RuleOut])
def list_rules(db: Session = Depends(get_db)):
    return [RuleOut.model_validate(r, from_attributes=True)
            for r in db.scalars(select(PreferenceRule).order_by(PreferenceRule.created_at))]


@router.delete("/preferences/{rule_id}", status_code=204)
def undo_rule(rule_id: str, db: Session = Depends(get_db)):
    """Undo a learned preference (restores everything it pushed down)."""
    rule = db.get(PreferenceRule, rule_id)
    if not rule:
        raise HTTPException(404, "Rule not found")
    rule.active = False
    db.commit()


@router.delete("/preferences", status_code=204)
def reset_rules(db: Session = Depends(get_db)):
    for r in db.scalars(select(PreferenceRule)):
        r.active = False
    db.commit()
