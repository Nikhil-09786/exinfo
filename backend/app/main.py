from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.routes import router
from app.core.config import settings
from app.database import Base, SessionLocal, engine
from app.seed import seed_if_empty

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # replace with Alembic migrations in Phase 2
    if settings.seed_mock_data:
        with SessionLocal() as db:
            seed_if_empty(db)
    yield


app = FastAPI(title="ExInfo API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC / "index.html")
