"""
Technical indicator computation service.

Takes OHLCV price history (list of dicts from market_data.py)
and computes RSI, MACD, Bollinger Bands, EMA, and SMA.

All computations use pandas-ta. The output is a dict of indicator
series + the latest values for quick API responses.
"""

import logging
from typing import Any

import pandas as pd
import pandas_ta as ta

from app.config import settings
from app.services.cache import get_cached, set_cached, indicators_key

logger = logging.getLogger(__name__)


def _to_dataframe(price_history: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(price_history)
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date").sort_index()
    df.columns = [c.lower() for c in df.columns]
    return df


async def compute_indicators(
    ticker: str,
    price_history: list[dict],
    period: str = "6mo",
) -> dict[str, Any]:
    """
    Compute RSI, MACD, Bollinger Bands, EMA(20), SMA(50) for given price history.
    Returns both full series and latest snapshot values.
    Cached by ticker + period.
    """
    cache_key = indicators_key(ticker, period)
    cached = await get_cached(cache_key)
    if cached is not None:
        logger.debug("Indicators cache hit: %s", cache_key)
        return cached

    df = _to_dataframe(price_history)

    # ── Indicators ──────────────────────────────────────────────────────────
    df.ta.rsi(length=14, append=True)           # RSI_14
    df.ta.macd(fast=12, slow=26, signal=9, append=True)  # MACD_12_26_9, MACDh_12_26_9, MACDs_12_26_9
    df.ta.bbands(length=20, std=2, append=True)  # BBL_20_2.0, BBM_20_2.0, BBU_20_2.0
    df.ta.ema(length=20, append=True)           # EMA_20
    df.ta.sma(length=50, append=True)           # SMA_50

    df = df.dropna()

    if df.empty:
        raise ValueError("Not enough price data to compute indicators. Use a longer period.")

    # ── Serialize full series ────────────────────────────────────────────────
    series_cols = {
        "rsi": "RSI_14",
        "macd": "MACD_12_26_9",
        "macd_signal": "MACDs_12_26_9",
        "macd_hist": "MACDh_12_26_9",
        "bb_upper": "BBU_20_2.0",
        "bb_mid": "BBM_20_2.0",
        "bb_lower": "BBL_20_2.0",
        "ema_20": "EMA_20",
        "sma_50": "SMA_50",
        "close": "close",
    }

    series = {}
    for name, col in series_cols.items():
        if col in df.columns:
            series[name] = df[col].round(4).tolist()

    dates = df.index.strftime("%Y-%m-%d").tolist()

    # ── Latest snapshot ──────────────────────────────────────────────────────
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else last

    latest = {
        "price": round(float(last["close"]), 2),
        "rsi": round(float(last.get("RSI_14", 0)), 2),
        "macd": round(float(last.get("MACD_12_26_9", 0)), 4),
        "macd_signal": round(float(last.get("MACDs_12_26_9", 0)), 4),
        "macd_hist": round(float(last.get("MACDh_12_26_9", 0)), 4),
        "bb_upper": round(float(last.get("BBU_20_2.0", 0)), 2),
        "bb_mid": round(float(last.get("BBM_20_2.0", 0)), 2),
        "bb_lower": round(float(last.get("BBL_20_2.0", 0)), 2),
        "ema_20": round(float(last.get("EMA_20", 0)), 2),
        "sma_50": round(float(last.get("SMA_50", 0)), 2),
    }

    # ── Signals ──────────────────────────────────────────────────────────────
    signals = _generate_signals(latest, last, prev)

    result = {
        "ticker": ticker.upper(),
        "period": period,
        "dates": dates,
        "series": series,
        "latest": latest,
        "signals": signals,
    }

    await set_cached(cache_key, result, settings.indicators_ttl)
    return result


def _generate_signals(
    latest: dict,
    last: pd.Series,
    prev: pd.Series,
) -> dict[str, str]:
    """
    Derive simple buy/sell/neutral signals from indicators.
    This is the quant part — extend this with your own strategies.
    """
    signals = {}

    # RSI signal
    rsi = latest["rsi"]
    if rsi < 30:
        signals["rsi"] = "oversold"
    elif rsi > 70:
        signals["rsi"] = "overbought"
    else:
        signals["rsi"] = "neutral"

    # MACD crossover signal
    macd_cross_up = (
        float(last.get("MACD_12_26_9", 0)) > float(last.get("MACDs_12_26_9", 0))
        and float(prev.get("MACD_12_26_9", 0)) <= float(prev.get("MACDs_12_26_9", 0))
    )
    macd_cross_down = (
        float(last.get("MACD_12_26_9", 0)) < float(last.get("MACDs_12_26_9", 0))
        and float(prev.get("MACD_12_26_9", 0)) >= float(prev.get("MACDs_12_26_9", 0))
    )
    if macd_cross_up:
        signals["macd"] = "bullish_crossover"
    elif macd_cross_down:
        signals["macd"] = "bearish_crossover"
    elif latest["macd"] > 0:
        signals["macd"] = "bullish"
    else:
        signals["macd"] = "bearish"

    # Bollinger Band position
    price = latest["price"]
    if price >= latest["bb_upper"]:
        signals["bb"] = "above_upper_band"
    elif price <= latest["bb_lower"]:
        signals["bb"] = "below_lower_band"
    else:
        signals["bb"] = "within_bands"

    # Trend signal (price vs moving averages)
    if price > latest["ema_20"] > latest["sma_50"]:
        signals["trend"] = "uptrend"
    elif price < latest["ema_20"] < latest["sma_50"]:
        signals["trend"] = "downtrend"
    else:
        signals["trend"] = "sideways"

    return signals
