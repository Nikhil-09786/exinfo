"""Pulls new items from every active source into the feed."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.connectors.base import TIMEOUT, ConnectorError
from app.connectors.registry import CONNECTORS
from app.core.config import settings
from app.database import SessionLocal
from app.intelligence.enrich import enrich_pending
from app.models import ContentItem, Feedback, Source

log = logging.getLogger("exinfo.sync")


def make_client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT)


def sync_source(db: Session, source: Source, client: httpx.Client) -> int:
    from app.api.routes import ingest

    conn = CONNECTORS.get(source.platform)
    source.last_synced_at = datetime.now(timezone.utc)
    try:
        if conn is None or source.kind not in conn.kinds:
            raise ConnectorError(f"{source.platform}/{source.kind} isn't supported yet")
        missing = conn.missing_config(source.kind)
        if missing:
            raise ConnectorError(f"Needs {missing}")
        items = conn.fetch(source, client)
        added = sum(1 for it in items if ingest(db, it, source_id=source.id, commit=False))
        source.last_error, source.last_added = None, added
        db.commit()
        return added
    except ConnectorError as e:
        db.rollback()
        source.last_error = str(e)
    except httpx.HTTPError as e:
        db.rollback()
        source.last_error = f"Network error ({type(e).__name__}) — are you online?"
    source.last_synced_at, source.last_added = datetime.now(timezone.utc), 0
    db.add(source)
    db.commit()
    return 0


def cleanup_old(db: Session) -> int:
    """Forget old posts you never kept. Saved, hand-filed and prioritised posts are never removed."""
    if settings.retention_days <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.retention_days)
    keep_out = (ContentItem.collected_at < cutoff) & ContentItem.saved.is_(False) \
        & ContentItem.hand_filed.is_(False) & ContentItem.manual_priority.is_(None)
    ids = list(db.scalars(select(ContentItem.id).where(keep_out)))
    if not ids:
        return 0
    db.execute(delete(Feedback).where(Feedback.content_id.in_(ids)))
    db.execute(delete(ContentItem).where(ContentItem.id.in_(ids)))
    db.commit()
    return len(ids)


def sync_all(client: httpx.Client | None = None) -> dict:
    own = client is None
    client = client or make_client()
    total, errors, enriched = 0, 0, 0
    try:
        with SessionLocal() as db:
            for s in db.scalars(select(Source).where(Source.active.is_(True))):
                total += sync_source(db, s, client)
                errors += s.last_error is not None
            # also labels posts captured by the extension since last time
            enriched = enrich_pending(db, client)
            cleaned = cleanup_old(db)
    finally:
        if own:
            client.close()
    return {"added": total, "errors": errors, "ai_labelled": enriched, "cleaned_up": cleaned}


async def background_loop():
    """Runs while the server is up. Errors never crash the server."""
    minutes = settings.sync_interval_minutes
    if minutes <= 0:
        return
    while True:
        try:
            res = await asyncio.to_thread(sync_all)
            log.info("auto-sync: %s", res)
        except Exception:  # noqa: BLE001
            log.exception("auto-sync failed")
        await asyncio.sleep(minutes * 60)
