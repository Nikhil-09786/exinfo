import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.insights import router as insights_router
from app.api.memory import router as memory_router
from app.api.routes import router
from app.api.sources import router as sources_router
from app.core.config import settings
from app.database import SessionLocal, upgrade_schema
from app.memory import seed_folders
from app.seed import seed_if_empty
from app.sync import background_loop

STATIC = Path(__file__).parent / "static"
logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    added = upgrade_schema()  # keeps your data; adds anything new versions need
    if added:
        logging.getLogger("exinfo").info("Database upgraded: added %s", ", ".join(added))
    with SessionLocal() as db:
        if settings.seed_mock_data:
            seed_if_empty(db)
        seed_folders(db)
    task = asyncio.create_task(background_loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="ExInfo API", version="0.4.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(sources_router)
app.include_router(memory_router)
app.include_router(insights_router)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC / "index.html")
