"""ExInfo Memory: sections (folders), auto-filing and read state.

Filing order for a new item:
  1. A person rule ("always file <author> into Friends") wins.
  2. Otherwise a section that auto-collects the item's category (Gaming <- gaming).
  3. Otherwise it stays unfiled. Anything you file by hand is never moved automatically.
"""
from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from app.models import ContentItem, MemoryFolder, PersonRule

DEFAULT_FOLDERS = [
    ("Friends", []),
    ("Family", []),
    ("Celebrities", ["entertainment"]),
    ("Career", ["career", "competition"]),
    ("Technology", ["ai_tech"]),
    ("Gaming", ["gaming"]),
    ("Travel", ["travel"]),
]


def seed_folders(db: Session) -> None:
    if db.scalar(select(MemoryFolder.id).limit(1)):
        return
    for i, (name, cats) in enumerate(DEFAULT_FOLDERS):
        db.add(MemoryFolder(name=name, auto_categories=cats, position=i))
    db.commit()
    refile_all(db)


def _person_folder(db: Session, item: ContentItem) -> str | None:
    if not item.author:
        return None
    for r in db.scalars(select(PersonRule).where(func.lower(PersonRule.author) == item.author.lower())):
        if r.platform in (None, item.platform):
            return r.folder_id
    return None


def _category_folder(db: Session, category: str) -> str | None:
    for f in db.scalars(select(MemoryFolder).order_by(MemoryFolder.position)):
        if category in (f.auto_categories or []):
            return f.id
    return None


def auto_file(db: Session, item: ContentItem) -> None:
    item.folder_id = _person_folder(db, item) or _category_folder(db, item.category)


def refile_all(db: Session, only_author: str | None = None) -> int:
    """Re-apply rules to items you didn't file by hand. Returns how many moved."""
    stmt = select(ContentItem).where(ContentItem.hand_filed.is_(False))
    if only_author:
        stmt = stmt.where(func.lower(ContentItem.author) == only_author.lower())
    changed = 0
    for item in db.scalars(stmt):
        before = item.folder_id
        auto_file(db, item)
        changed += before != item.folder_id
    db.commit()
    return changed


def folder_counts(db: Session) -> dict[str, tuple[int, int]]:
    """folder_id -> (total, unread)."""
    unread = func.sum(case((ContentItem.read.is_(False), 1), else_=0))
    rows = db.execute(select(ContentItem.folder_id, func.count(), unread)
                      .where(ContentItem.folder_id.isnot(None)).group_by(ContentItem.folder_id))
    return {fid: (total, int(u or 0)) for fid, total, u in rows}


def unfile_folder(db: Session, folder_id: str) -> None:
    db.execute(update(ContentItem).where(ContentItem.folder_id == folder_id)
               .values(folder_id=None, hand_filed=False))
