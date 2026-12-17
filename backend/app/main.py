import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.routes import router
from app.api.sources import router as sources_router
from app.core.config import settings
from app.database import Base, SessionLocal, engine
from app.seed import seed_if_empty
from app.sync import background_loop

STATIC = Path(__file__).parent / "static"
logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # replace with Alembic migrations later
    if settings.seed_mock_data:
        with SessionLocal() as db:
            seed_if_empty(db)
    task = asyncio.create_task(background_loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="ExInfo API", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(sources_router)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC / "index.html")
