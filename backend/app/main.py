import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.api.data import router as data_router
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


app = FastAPI(title="ExInfo API", version="0.5.0", lifespan=lifespan)
EXTRA_ORIGINS = {o.strip().rstrip("/") for o in settings.extra_origins.split(",") if o.strip() and o.strip() != "*"}
ALLOWED_HOSTS = {h.strip().lower() for h in settings.allowed_hosts.split(",") if h.strip()}


def _host_only(host: str) -> str:
    host = host.lower()
    if host.startswith("["):  # IPv6 like [::1]:8000
        return host.split("]")[0] + "]"
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def origin_allowed(origin: str, host_header: str) -> bool:
    if origin.startswith("chrome-extension://") or origin in EXTRA_ORIGINS:
        return True
    return urlsplit(origin).netloc.lower() == host_header.lower()  # the dashboard itself


@app.middleware("http")
async def local_only_guard(request: Request, call_next):
    """Keep ExInfo private to you: other websites and rebinding tricks get 403."""
    host = request.headers.get("host", "")
    if _host_only(host) not in ALLOWED_HOSTS:
        return JSONResponse({"detail": "Host not allowed. Add it to ALLOWED_HOSTS in backend/.env."}, 403)
    origin = request.headers.get("origin")
    if origin and origin != "null" and not origin_allowed(origin, host):
        return JSONResponse({"detail": "This website isn't allowed to use ExInfo."}, 403)
    if origin == "null" and request.method not in ("GET", "HEAD", "OPTIONS"):
        return JSONResponse({"detail": "Blocked."}, 403)
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,  # lets the extension popup read responses; added last so it runs first
    allow_origin_regex=r"^chrome-extension://[a-p]{32}$",
    allow_origins=sorted(EXTRA_ORIGINS),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
app.include_router(router)
app.include_router(sources_router)
app.include_router(memory_router)
app.include_router(insights_router)
app.include_router(data_router)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC / "index.html")
