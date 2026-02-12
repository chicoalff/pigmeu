from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.credentials import router as credentials_router
from src.api.dependencies import get_submission_repo
from src.api.ingest import router as ingest_router
from src.api.prompts import router as prompts_router
from src.api.publishing import router as publishing_router
from src.api.tasks import router as tasks_router
from src.config import settings
from src.db.connection import connect_to_mongo, disconnect_from_mongo
from src.db.migrations import run_migrations
from src.db.repositories import SubmissionRepository
from src.logger import configure_logging
from src.models.schemas import StatsResponse

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title=settings.app_name, version="1.0.0")
configure_logging()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest_router)
app.include_router(tasks_router)
app.include_router(prompts_router)
app.include_router(credentials_router)
app.include_router(publishing_router)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.on_event("startup")
async def _startup() -> None:
    await connect_to_mongo()
    await run_migrations()


@app.on_event("shutdown")
async def _shutdown() -> None:
    await disconnect_from_mongo()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


@app.get("/stats", response_model=StatsResponse)
async def stats(
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> StatsResponse:
    data = await submission_repo.stats()
    return StatsResponse(**data)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
