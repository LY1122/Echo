"""FastAPI app — REST surface for the Next.js frontend."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from ..config import settings
from ..core import setup_logging
from .routes import diary, graph_routes, health, memories, photos, profile, query


@asynccontextmanager
async def _lifespan(app: FastAPI):
    setup_logging()
    yield


app = FastAPI(
    title="Echo API",
    version="0.1.0",
    description="Agentic AI pet memorial companion",
    lifespan=_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(health.router)
app.include_router(profile.router)
app.include_router(diary.router)
app.include_router(query.router)
app.include_router(memories.router)
app.include_router(graph_routes.router)
app.include_router(photos.router)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def root() -> str:
    return "<h1>Echo API</h1><p>See <a href='/docs'>/docs</a>.</p>"
