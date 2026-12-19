from collections import Counter
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.routes import PRIORITY_ORDER, folder_names, to_feed_item
from app.core.config import settings
from app.database import get_db
from app.intelligence import ask as ask_engine
from app.intelligence.enrich import enrich_pending
from app.models import ContentItem, PreferenceRule
from app.schemas import AskIn, AskOut, DigestOut

router = APIRouter(prefix="/api")


def make_ai_client() -> httpx.Client:
    return httpx.Client(timeout=60)


@router.get("/digest", response_model=DigestOut)
def digest(hours: int = Query(default=24, ge=1, le=24 * 30), db: Session = Depends(get_db)):
    """'What did I miss?' — everything new in the last N hours, ranked and grouped."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    items = list(db.scalars(select(ContentItem).where(or_(ContentItem.collected_at >= since,
                                                          ContentItem.published_at >= since))))
    rules = list(db.scalars(select(PreferenceRule)))
    names = folder_names(db)
    ranked = sorted((to_feed_item(i, rules, names) for i in items),
                    key=lambda f: (PRIORITY_ORDER[f.priority], -f.score))
    visible = [f for f in ranked if f.priority not in ("P4", "SUPPRESSED")]
    return DigestOut(
        hours=hours, total_new=len(items),
        by_platform=dict(Counter(f.platform for f in ranked).most_common()),
        by_section=dict(Counter(f.folder for f in ranked if f.folder).most_common()),
        top=[f for f in visible if f.priority in ("P0", "P1")][:8] or visible[:5],
        opportunities=[f for f in visible if f.category in ("career", "competition")][:6],
        pushed_down=len(ranked) - len(visible),
    )


@router.post("/ask", response_model=AskOut)
def ask(data: AskIn, db: Session = Depends(get_db)):
    names = folder_names(db)
    filters, terms = ask_engine.parse(data.question, names)
    found = ask_engine.retrieve(list(db.scalars(select(ContentItem))), filters, terms)
    rules = list(db.scalars(select(PreferenceRule)))
    sources = [to_feed_item(i, rules, names) for i in found]

    answer, used_ai = ask_engine.plain_answer(data.question, found, filters), False
    if found and settings.llm_api_key:
        try:
            with make_ai_client() as client:
                answer, used_ai = ask_engine.ai_answer(data.question, found, client), True
        except (httpx.HTTPError, KeyError, ValueError):
            answer += "\n\n(AI answer unavailable right now — showing matching posts instead.)"
    return AskOut(answer=answer, used_ai=used_ai, sources=sources)


@router.post("/enrich")
def enrich_now(db: Session = Depends(get_db)):
    """Label new posts with AI right now (needs LLM_API_KEY)."""
    if not settings.llm_api_key:
        return {"ai_labelled": 0, "note": "Add LLM_API_KEY to backend/.env to turn on AI labelling."}
    with make_ai_client() as client:
        return {"ai_labelled": enrich_pending(db, client)}


@router.get("/status")
def status(db: Session = Depends(get_db)):
    """What's switched on — shown in Settings."""
    from sqlalchemy import func

    from app.models import Source
    return {
        "ai": bool(settings.llm_api_key), "ai_model": settings.llm_model if settings.llm_api_key else None,
        "reddit": bool(settings.reddit_client_id and settings.reddit_client_secret),
        "youtube_search": bool(settings.youtube_api_key),
        "sync_minutes": settings.sync_interval_minutes, "retention_days": settings.retention_days,
        "items": db.scalar(select(func.count()).select_from(ContentItem)) or 0,
        "sources": db.scalar(select(func.count()).select_from(Source)) or 0,
    }
