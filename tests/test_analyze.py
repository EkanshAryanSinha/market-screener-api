"""
Tests for /analyze endpoint.

Uses httpx's AsyncClient with the FastAPI test transport.
Mock yfinance calls so tests don't hit the network.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from app.main import app

client = TestClient(app)


# ── Sample price history fixture ──────────────────────────────────────────────
SAMPLE_PRICES = [
    {"date": f"2024-0{i+1}-01", "open": 150.0, "high": 155.0, "low": 148.0, "close": 152.0 + i, "volume": 1_000_000}
    for i in range(60)  # 60 days of fake data
]


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@patch("app.routers.analyze.get_price_history", new_callable=AsyncMock)
@patch("app.routers.analyze.compute_indicators", new_callable=AsyncMock)
def test_analyze_valid_ticker(mock_indicators, mock_prices):
    mock_prices.return_value = SAMPLE_PRICES
    mock_indicators.return_value = {
        "ticker": "AAPL",
        "period": "6mo",
        "dates": ["2024-01-01"],
        "series": {"rsi": [55.0], "close": [152.0]},
        "latest": {"price": 165.0, "rsi": 55.0, "macd": 0.5, "macd_signal": 0.3,
                   "macd_hist": 0.2, "bb_upper": 170.0, "bb_mid": 160.0,
                   "bb_lower": 150.0, "ema_20": 162.0, "sma_50": 158.0},
        "signals": {"rsi": "neutral", "macd": "bullish", "bb": "within_bands", "trend": "uptrend"},
    }

    resp = client.get("/analyze/AAPL?period=6mo")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ticker"] == "AAPL"
    assert "latest" in data
    assert "signals" in data
    assert data["signals"]["trend"] == "uptrend"


@patch("app.routers.analyze.get_price_history", new_callable=AsyncMock)
def test_analyze_invalid_ticker(mock_prices):
    mock_prices.side_effect = ValueError("No data returned for ticker 'FAKEXYZ'.")
    resp = client.get("/analyze/FAKEXYZ")
    assert resp.status_code == 404


def test_analyze_invalid_period():
    resp = client.get("/analyze/AAPL?period=10y")
    assert resp.status_code == 400
