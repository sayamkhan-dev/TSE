"""
main.py — FastAPI Application Entry Point
Tactical Sketch Engine (TSE) Backend

Start with:
    uvicorn main:app --reload --host 0.0.0.0 --port 8000
"""
import logging
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.upload import router as upload_router
from api.process import router as process_router
from api.download import router as download_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s"
)

app = FastAPI(
    title="Tactical Sketch Engine",
    description="Convert football footage into clean tactical-style animation.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Allow frontend origins — ALLOWED_ORIGINS env var (comma-separated) or localhost fallback
_raw = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
ALLOWED_ORIGINS = [o.strip() for o in _raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router, tags=["Upload"])
app.include_router(process_router, tags=["Process"])
app.include_router(download_router, tags=["Download"])


@app.get("/", tags=["Health"])
async def root():
    return {"service": "Tactical Sketch Engine", "status": "online", "version": "0.1.0"}


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}
