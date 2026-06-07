"""
Pydantic schemas for request/response validation.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


# ── Analyze ───────────────────────────────────────────────────────────────────

class AnalyzeResponse(BaseModel):
    ticker: str
    period: str
    dates: list[str]
    series: dict[str, list[float]]
    latest: dict[str, float]
    signals: dict[str, str]


# ── Screen ────────────────────────────────────────────────────────────────────

class ScreenFilters(BaseModel):
    tickers: list[str] = Field(..., min_length=1, max_length=50)
    period: str = "6mo"

    # RSI filters
    rsi_min: float | None = Field(None, ge=0, le=100)
    rsi_max: float | None = Field(None, ge=0, le=100)

    # Trend filter
    trend: str | None = Field(None, pattern="^(uptrend|downtrend|sideways)$")

    # MACD signal filter
    macd_signal: str | None = Field(
        None,
        pattern="^(bullish|bearish|bullish_crossover|bearish_crossover)$",
    )

    # Price vs BB filter
    bb_position: str | None = Field(
        None,
        pattern="^(above_upper_band|below_lower_band|within_bands)$",
    )

    @field_validator("tickers")
    @classmethod
    def upper_tickers(cls, v: list[str]) -> list[str]:
        return [t.strip().upper() for t in v]


class ScreenResult(BaseModel):
    ticker: str
    price: float
    rsi: float
    trend: str
    macd_signal: str
    bb_position: str
    passed: bool


class ScreenResponse(BaseModel):
    total_screened: int
    passed: int
    results: list[ScreenResult]


# ── Portfolio ─────────────────────────────────────────────────────────────────

class HoldingCreate(BaseModel):
    ticker: str
    quantity: float = Field(..., gt=0)
    avg_buy_price: float = Field(..., gt=0)

    @field_validator("ticker")
    @classmethod
    def upper_ticker(cls, v: str) -> str:
        return v.strip().upper()


class HoldingResponse(BaseModel):
    id: int
    ticker: str
    quantity: float
    avg_buy_price: float
    current_price: float | None = None
    pnl: float | None = None
    pnl_pct: float | None = None

    model_config = {"from_attributes": True}


class PortfolioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)


class PortfolioResponse(BaseModel):
    id: int
    name: str
    created_at: datetime
    holdings: list[HoldingResponse] = []
    total_invested: float | None = None
    total_current: float | None = None
    total_pnl: float | None = None
    total_pnl_pct: float | None = None

    model_config = {"from_attributes": True}
