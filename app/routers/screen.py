"""
/screen — filter a list of tickers by technical indicator conditions.

Example:
  POST /screen
  {
    "tickers": ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA"],
    "rsi_min": 30,
    "rsi_max": 60,
    "trend": "uptrend",
    "macd_signal": "bullish"
  }
"""

import hashlib
import json
import logging

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.models.schemas import ScreenFilters, ScreenResponse, ScreenResult
from app.services.cache import get_cached, screen_key, set_cached
from app.services.indicators import compute_indicators
from app.services.market_data import get_price_history

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/screen", tags=["screen"])


@router.post("/", response_model=ScreenResponse)
async def screen_tickers(filters: ScreenFilters):
    """
    Run a technical screen across multiple tickers.
    Returns all tickers with their indicator snapshot, flagging which ones passed all filters.

    Tip: start with a small list (5–20 tickers) — each ticker requires a separate yfinance call.
    Results are cached for 10 minutes.
    """
    # Cache key based on filter inputs
    filters_hash = hashlib.md5(
        json.dumps(filters.model_dump(), sort_keys=True).encode()
    ).hexdigest()[:12]

    cache_key = screen_key(filters_hash)
    cached = await get_cached(cache_key)
    if cached is not None:
        logger.debug("Screen cache hit: %s", cache_key)
        return cached

    results: list[ScreenResult] = []

    for ticker in filters.tickers:
        try:
            price_history = await get_price_history(ticker, period=filters.period)
            analysis = await compute_indicators(ticker, price_history, period=filters.period)
        except Exception as e:
            logger.warning("Skipping %s — %s", ticker, e)
            continue

        latest = analysis["latest"]
        signals = analysis["signals"]

        passed = _apply_filters(latest, signals, filters)

        results.append(
            ScreenResult(
                ticker=ticker,
                price=latest["price"],
                rsi=latest["rsi"],
                trend=signals.get("trend", "unknown"),
                macd_signal=signals.get("macd", "unknown"),
                bb_position=signals.get("bb", "unknown"),
                passed=passed,
            )
        )

    response = ScreenResponse(
        total_screened=len(results),
        passed=sum(1 for r in results if r.passed),
        results=results,
    )

    await set_cached(cache_key, response.model_dump(), settings.screen_results_ttl)
    return response


def _apply_filters(
    latest: dict,
    signals: dict,
    filters: ScreenFilters,
) -> bool:
    if filters.rsi_min is not None and latest["rsi"] < filters.rsi_min:
        return False
    if filters.rsi_max is not None and latest["rsi"] > filters.rsi_max:
        return False
    if filters.trend is not None and signals.get("trend") != filters.trend:
        return False
    if filters.macd_signal is not None and signals.get("macd") != filters.macd_signal:
        return False
    if filters.bb_position is not None and signals.get("bb") != filters.bb_position:
        return False
    return True
