"""FastAPI application entrypoint for IaC Composer."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.config import settings
from backend.database import init_db
from backend.routers import messages, projects, research


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables on startup.
    init_db()
    yield


app = FastAPI(title=settings.app_title, version=settings.app_version, lifespan=lifespan)

app.include_router(projects.router)
app.include_router(messages.router)
app.include_router(research.router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}