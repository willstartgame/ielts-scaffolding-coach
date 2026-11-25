"""FastAPI application entry point for the IELTS Scaffolding Coach backend."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import dashboard, essays

_DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def _resolve_cors_origins() -> list[str]:
    raw = os.environ.get("CORS_ALLOW_ORIGINS", "").strip()
    if not raw:
        return _DEFAULT_CORS_ORIGINS
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or _DEFAULT_CORS_ORIGINS


app = FastAPI(
    title="IELTS Scaffolding Coach API",
    description="雅思寫作鷹架教練後端 API (Phase 4)",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_resolve_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def health_check() -> dict[str, str]:
    """Return a basic health status payload."""
    return {"status": "ok", "message": "IELTS Scaffolding Coach API is running"}


app.include_router(essays.router)
app.include_router(dashboard.router)
