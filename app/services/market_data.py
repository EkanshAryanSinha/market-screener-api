"""
Market data service — wraps yfinance with Redis caching.

yfinance is rate-limited and slow for bulk calls, so we cache aggressively.
All returned data is plain dicts/lists so it's JSON-serializable for caching.
"""

import logging
from typing import Any

import yfinance as yf

from app.config import settings
from app.services.cache import get_cached, set_cached, price_key

logger = logging.getLogger(__name__)

VALID_PERIODS = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"}
VALID_INTERVALS = {"1m", "5m", "15m", "30m", "1h", "1d", "1wk", "1mo"}


async def get_price_history(
    ticker: str,
    period: str = "6mo",
    interval: str = "1d",
) -> list[dict[str, Any]]:
    """
    Fetch OHLCV price history for a ticker.
    Returns a list of candle dicts, most recent last.
    Cached for settings.market_data_ttl seconds.
    """
    if period not in VALID_PERIODS:
        raise ValueError(f"Invalid period '{period}'. Choose from {VALID_PERIODS}")
    if interval not in VALID_INTERVALS:
        raise ValueError(f"Invalid interval '{interval}'. Choose from {VALID_INTERVALS}")

    cache_key = price_key(ticker, f"{period}:{interval}")
    cached = await get_cached(cache_key)
    if cached is not None:
        logger.debug("Cache hit: %s", cache_key)
        return cached

    logger.info("Fetching price history: ticker=%s period=%s interval=%s", ticker, period, interval)
    tk = yf.Ticker(ticker)
    df = tk.history(period=period, interval=interval)

    if df.empty:
        raise ValueError(f"No data returned for ticker '{ticker}'. Check if the symbol is valid.")

    df = df.reset_index()
    df.columns = [c.lower().replace(" ", "_") for c in df.columns]

    records = df[["date", "open", "high", "low", "close", "volume"]].to_dict(orient="records")

    await set_cached(cache_key, records, settings.market_data_ttl)
    return records


async def get_ticker_info(ticker: str) -> dict[str, Any]:
    """
    Fetch basic ticker metadata (name, sector, market cap, PE ratio, etc.).
    Cached for 1 hour since this data changes slowly.
    """
    cache_key = f"info:{ticker.upper()}"
    cached = await get_cached(cache_key)
    if cached is not None:
        return cached

    logger.info("Fetching ticker info: %s", ticker)
    tk = yf.Ticker(ticker)
    info = tk.info

    if not info or info.get("regularMarketPrice") is None:
        raise ValueError(f"Could not fetch info for ticker '{ticker}'.")

    # Pull only the fields we care about
    result = {
        "ticker": ticker.upper(),
        "name": info.get("longName") or info.get("shortName", ""),
        "sector": info.get("sector", ""),
        "industry": info.get("industry", ""),
        "market_cap": info.get("marketCap"),
        "pe_ratio": info.get("trailingPE"),
        "forward_pe": info.get("forwardPE"),
        "price": info.get("regularMarketPrice"),
        "52w_high": info.get("fiftyTwoWeekHigh"),
        "52w_low": info.get("fiftyTwoWeekLow"),
        "avg_volume": info.get("averageVolume"),
        "dividend_yield": info.get("dividendYield"),
        "beta": info.get("beta"),
        "eps": info.get("trailingEps"),
    }

    await set_cached(cache_key, result, 3600)  # 1 hr TTL
    return result
