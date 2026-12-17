from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.connectors.registry import CONNECTORS
from app.database import get_db
from app.models import ContentItem, Source
from app.schemas import SourceIn, SourceOut
from app.sync import make_client, sync_all, sync_source

router = APIRouter(prefix="/api")

VALID = {("reddit", "subreddit"), ("youtube", "channel"), ("youtube", "search"), ("web", "rss")}


def _out(s: Source) -> SourceOut:
    conn = CONNECTORS.get(s.platform)
    needs = conn.missing_config(s.kind) if conn else "a connector"
    return SourceOut(id=s.id, platform=s.platform, kind=s.kind, value=s.value, label=s.label, active=s.active,
                     last_synced_at=s.last_synced_at.replace(tzinfo=timezone.utc)
                     if s.last_synced_at and s.last_synced_at.tzinfo is None else s.last_synced_at, last_error=s.last_error, last_added=s.last_added,
                     ready=needs is None, needs=needs)


@router.get("/sources", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)):
    return [_out(s) for s in db.scalars(select(Source).order_by(Source.created_at))]


@router.post("/sources", response_model=SourceOut, status_code=201)
def add_source(data: SourceIn, db: Session = Depends(get_db)):
    if (data.platform, data.kind) not in VALID:
        raise HTTPException(422, f"{data.platform} doesn't support '{data.kind}'")
    value = data.value.strip()
    if db.scalar(select(Source.id).where(Source.platform == data.platform, Source.kind == data.kind,
                                         Source.value == value)):
        raise HTTPException(409, "You already follow this source")
    s = Source(platform=data.platform, kind=data.kind, value=value, label=data.label)
    db.add(s)
    db.commit()
    db.refresh(s)
    with make_client() as client:  # first pull right away so the feed fills up
        sync_source(db, s, client)
    db.refresh(s)
    return _out(s)


@router.delete("/sources/{source_id}", status_code=204)
def remove_source(source_id: str, db: Session = Depends(get_db)):
    s = db.get(Source, source_id)
    if not s:
        raise HTTPException(404, "Source not found")
    db.delete(s)  # items already collected stay (saved ones especially)
    db.commit()


@router.post("/sources/{source_id}/sync", response_model=SourceOut)
def sync_one(source_id: str, db: Session = Depends(get_db)):
    s = db.get(Source, source_id)
    if not s:
        raise HTTPException(404, "Source not found")
    with make_client() as client:
        sync_source(db, s, client)
    db.refresh(s)
    return _out(s)


@router.post("/sync")
def sync_everything():
    return sync_all()


@router.delete("/mock-data")
def clear_mock(db: Session = Depends(get_db)):
    n = db.execute(delete(ContentItem).where(ContentItem.is_mock.is_(True))).rowcount
    db.commit()
    return {"deleted": n}
