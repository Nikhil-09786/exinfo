"""Your data, your control: export everything, or delete everything."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.memory import seed_folders
from app.models import ContentItem, Feedback, MemoryFolder, PersonRule, PreferenceRule, Source

router = APIRouter(prefix="/api")

TABLES = [("posts", ContentItem), ("sections", MemoryFolder), ("people_rules", PersonRule),
          ("preferences", PreferenceRule), ("feedback", Feedback), ("sources", Source)]


def _row(obj) -> dict:
    out = {}
    for col in obj.__table__.columns:
        v = getattr(obj, col.name)
        out[col.name] = v.isoformat() if isinstance(v, datetime) else v
    return out


@router.get("/export")
def export_all(db: Session = Depends(get_db)):
    """Everything ExInfo stores, as one JSON file. No API keys are included."""
    data = {"exported_at": datetime.now(timezone.utc).isoformat(), "app": "ExInfo", "version": 1}
    for name, model in TABLES:
        data[name] = [_row(o) for o in db.scalars(select(model))]
    stamp = datetime.now().strftime("%Y-%m-%d")
    return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="exinfo-export-{stamp}.json"'})


@router.delete("/data")
def delete_all(confirm: str = Query(..., description='Must be "DELETE"'), db: Session = Depends(get_db)):
    """Wipe all posts, sections, rules, preferences and sources. Can't be undone."""
    if confirm != "DELETE":
        raise HTTPException(400, 'To delete everything, confirm with "DELETE".')
    counts = {}
    for name, model in [("feedback", Feedback), ("posts", ContentItem), ("people_rules", PersonRule),
                        ("preferences", PreferenceRule), ("sources", Source), ("sections", MemoryFolder)]:
        counts[name] = db.execute(delete(model)).rowcount
    db.commit()
    seed_folders(db)  # fresh default sections
    return {"deleted": counts}
