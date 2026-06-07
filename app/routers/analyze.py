"""
/analyze/{ticker} — fetch price history and compute technical indicators.

Example:
  GET /analyze/AAPL?period=3mo
  GET /analyze/RELIANCE.NS?period=6mo
"""

import logging

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import AnalyzeResponse
from app.services.indicators import compute_indicators
from app.services.market_data import get_price_history

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analyze", tags=["analyze"])

VALID_PERIODS = {"1mo", "3mo", "6mo", "1y", "2y"}


@router.get("/{ticker}", response_model=AnalyzeResponse)
async def analyze_ticker(
    ticker: str,
    period: str = Query(default="6mo", description="Period: 1mo | 3mo | 6mo | 1y | 2y"),
):
    """
    Return OHLCV history + RSI, MACD, Bollinger Bands, EMA(20), SMA(50)
    and a set of simple buy/sell/neutral signals for a given ticker.

    For Indian stocks, append `.NS` (NSE) or `.BO` (BSE):
      - RELIANCE.NS, INFY.NS, TCS.NS
    For US stocks, use the plain ticker:
      - AAPL, MSFT, GOOGL
    """
    ticker = ticker.strip().upper()

    if period not in VALID_PERIODS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid period '{period}'. Valid options: {sorted(VALID_PERIODS)}",
        )

    try:
        price_history = await get_price_history(ticker, period=period)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Failed to fetch price history for %s", ticker)
        raise HTTPException(status_code=502, detail="Failed to fetch market data.")

    try:
        result = await compute_indicators(ticker, price_history, period=period)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception:
        logger.exception("Failed to compute indicators for %s", ticker)
        raise HTTPException(status_code=500, detail="Indicator computation failed.")

    return result
