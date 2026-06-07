"""
Market Data Screener API
========================
A FastAPI application for technical analysis, stock screening,
and portfolio tracking with Redis caching and PostgreSQL persistence.

Author: Ekansh Aryan Sinha
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db.session import create_tables
from app.routers import analyze, portfolio, screen
from app.services.cache import close_redis

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


app = FastAPI(
    title="Market Data Screener API",
    description=(
        "REST API for technical analysis, stock screening (RSI, MACD, Bollinger Bands), "
        "and portfolio P&L tracking. Backed by Redis caching and PostgreSQL."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze.router)
app.include_router(screen.router)
app.include_router(portfolio.router)


@app.on_event("startup")
async def on_startup() -> None:
    logger.info("Starting up — environment: %s", settings.app_env)
    if settings.app_env == "development":
        await create_tables()
        logger.info("Database tables created/verified.")


@app.on_event("shutdown")
async def on_shutdown() -> None:
    await close_redis()
    logger.info("Redis connection closed.")


@app.get("/health", tags=["meta"])
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/", tags=["meta"])
async def root():
    return {
        "message": "Market Data Screener API",
        "docs": "/docs",
        "endpoints": {
            "analyze": "GET /analyze/{ticker}?period=6mo",
            "screen": "POST /screen",
            "portfolio": "GET/POST /portfolio",
        },
    }
