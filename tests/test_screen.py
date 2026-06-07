"""
Tests for /screen endpoint.
"""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

MOCK_ANALYSIS = {
    "ticker": "AAPL",
    "period": "6mo",
    "dates": [],
    "series": {},
    "latest": {"price": 165.0, "rsi": 45.0, "macd": 0.5, "macd_signal": 0.3,
               "macd_hist": 0.2, "bb_upper": 170.0, "bb_mid": 160.0,
               "bb_lower": 150.0, "ema_20": 162.0, "sma_50": 155.0},
    "signals": {"rsi": "neutral", "macd": "bullish", "bb": "within_bands", "trend": "uptrend"},
}


@patch("app.routers.screen.get_cached", new_callable=AsyncMock, return_value=None)
@patch("app.routers.screen.set_cached", new_callable=AsyncMock)
@patch("app.routers.screen.get_price_history", new_callable=AsyncMock, return_value=[])
@patch("app.routers.screen.compute_indicators", new_callable=AsyncMock, return_value=MOCK_ANALYSIS)
def test_screen_returns_results(mock_ind, mock_prices, mock_set, mock_get):
    resp = client.post("/screen/", json={
        "tickers": ["AAPL", "MSFT"],
        "rsi_min": 30,
        "rsi_max": 70,
        "trend": "uptrend",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "results" in data
    assert data["total_screened"] >= 1


def test_screen_empty_tickers():
    resp = client.post("/screen/", json={"tickers": []})
    assert resp.status_code == 422  # Pydantic validation error


def test_screen_invalid_trend():
    resp = client.post("/screen/", json={
        "tickers": ["AAPL"],
        "trend": "moonrocket",  # invalid
    })
    assert resp.status_code == 422
