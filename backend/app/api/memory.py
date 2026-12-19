from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes import folder_names, to_feed_item
from app.database import get_db
from app.memory import folder_counts, refile_all, unfile_folder
from app.models import ContentItem, MemoryFolder, PersonRule, PreferenceRule
from app.schemas import FeedItem, FileIn, FolderIn, FolderOut, ItemPatch, PersonRuleOut

router = APIRouter(prefix="/api")

CATEGORIES = {"career", "competition", "ai_tech", "travel", "gaming", "entertainment", "motivational",
              "promotional", "other"}


def _folder_out(db: Session, f: MemoryFolder, counts: dict) -> FolderOut:
    people = [r.author for r in db.scalars(select(PersonRule).where(PersonRule.folder_id == f.id))]
    total, unread = counts.get(f.id, (0, 0))
    return FolderOut(id=f.id, name=f.name, auto_categories=f.auto_categories or [], total=total,
                     unread=unread, people=people)


def _get_folder(db: Session, folder_id: str) -> MemoryFolder:
    f = db.get(MemoryFolder, folder_id)
    if not f:
        raise HTTPException(404, "Section not found")
    return f


@router.get("/folders", response_model=list[FolderOut])
def list_folders(db: Session = Depends(get_db)):
    counts = folder_counts(db)
    return [_folder_out(db, f, counts) for f in db.scalars(select(MemoryFolder).order_by(MemoryFolder.position))]


@router.post("/folders", response_model=FolderOut, status_code=201)
def create_folder(data: FolderIn, db: Session = Depends(get_db)):
    name = data.name.strip()
    if db.scalar(select(MemoryFolder.id).where(func.lower(MemoryFolder.name) == name.lower())):
        raise HTTPException(409, "You already have a section with that name")
    bad = set(data.auto_categories) - CATEGORIES
    if bad:
        raise HTTPException(422, f"Unknown categories: {', '.join(sorted(bad))}")
    pos = (db.scalar(select(func.max(MemoryFolder.position))) or 0) + 1
    f = MemoryFolder(name=name, auto_categories=data.auto_categories, position=pos)
    db.add(f)
    db.commit()
    if data.auto_categories:
        refile_all(db)
    return _folder_out(db, f, folder_counts(db))


@router.patch("/folders/{folder_id}", response_model=FolderOut)
def update_folder(folder_id: str, data: FolderIn, db: Session = Depends(get_db)):
    f = _get_folder(db, folder_id)
    bad = set(data.auto_categories) - CATEGORIES
    if bad:
        raise HTTPException(422, f"Unknown categories: {', '.join(sorted(bad))}")
    f.name, f.auto_categories = data.name.strip(), data.auto_categories
    db.commit()
    refile_all(db)
    return _folder_out(db, f, folder_counts(db))


@router.delete("/folders/{folder_id}", status_code=204)
def delete_folder(folder_id: str, db: Session = Depends(get_db)):
    """Removes the section. Its posts stay in ExInfo, just unfiled."""
    f = _get_folder(db, folder_id)
    unfile_folder(db, f.id)
    for r in db.scalars(select(PersonRule).where(PersonRule.folder_id == f.id)):
        db.delete(r)
    db.delete(f)
    db.commit()
    refile_all(db)


@router.post("/content/{content_id}/file", response_model=FeedItem)
def file_item(content_id: str, data: FileIn, db: Session = Depends(get_db)):
    item = db.get(ContentItem, content_id)
    if not item:
        raise HTTPException(404, "Content not found")
    if data.folder_id:
        _get_folder(db, data.folder_id)
    item.folder_id, item.hand_filed = data.folder_id, data.folder_id is not None
    if data.always_for_author:
        if not item.author or not data.folder_id:
            raise HTTPException(400, "Need a person and a section to make an always-file rule")
        for old in db.scalars(select(PersonRule).where(func.lower(PersonRule.author) == item.author.lower(),
                                                        PersonRule.platform == item.platform)):
            db.delete(old)
        db.add(PersonRule(author=item.author, platform=item.platform, folder_id=data.folder_id))
        db.commit()
        refile_all(db, only_author=item.author)
    db.commit()
    db.refresh(item)
    return to_feed_item(item, list(db.scalars(select(PreferenceRule))), folder_names(db))


@router.patch("/content/{content_id}", response_model=FeedItem)
def patch_item(content_id: str, data: ItemPatch, db: Session = Depends(get_db)):
    item = db.get(ContentItem, content_id)
    if not item:
        raise HTTPException(404, "Content not found")
    if data.read is not None:
        item.read = data.read
    if data.manual_priority is not None:
        item.manual_priority = None if data.manual_priority == "none" else data.manual_priority
    db.commit()
    db.refresh(item)
    return to_feed_item(item, list(db.scalars(select(PreferenceRule))), folder_names(db))


@router.post("/folders/{folder_id}/read-all", status_code=204)
def mark_folder_read(folder_id: str, db: Session = Depends(get_db)):
    _get_folder(db, folder_id)
    for item in db.scalars(select(ContentItem).where(ContentItem.folder_id == folder_id)):
        item.read = True
    db.commit()


@router.get("/people", response_model=list[PersonRuleOut])
def list_people(db: Session = Depends(get_db)):
    names = folder_names(db)
    return [PersonRuleOut(id=r.id, author=r.author, platform=r.platform, folder_id=r.folder_id,
                          folder=names.get(r.folder_id, "?"))
            for r in db.scalars(select(PersonRule).order_by(PersonRule.author))]


@router.delete("/people/{rule_id}", status_code=204)
def delete_person(rule_id: str, db: Session = Depends(get_db)):
    r = db.get(PersonRule, rule_id)
    if not r:
        raise HTTPException(404, "Rule not found")
    author = r.author
    db.delete(r)
    db.commit()
    refile_all(db, only_author=author)
