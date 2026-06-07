# Market Data Screener API

A production-style REST API for **technical analysis**, **stock screening**, and **portfolio P&L tracking** — built with FastAPI, Redis, and PostgreSQL.

## Features

- **`GET /analyze/{ticker}`** — Compute RSI, MACD, Bollinger Bands, EMA(20), SMA(50) with buy/sell signals
- **`POST /screen`** — Filter a list of tickers by indicator conditions (RSI range, trend, MACD signal, BB position)
- **`GET/POST /portfolio`** — Track holdings with live P&L fetched from market data
- **Redis caching** — Market data and indicator results cached with configurable TTLs (no redundant yfinance calls)
- **Async throughout** — Built on async FastAPI + asyncpg + aioredis
- **OpenAPI docs** auto-generated at `/docs`

## Tech Stack

`FastAPI` · `PostgreSQL` · `Redis` · `SQLAlchemy (async)` · `yfinance` · `pandas-ta` · `Docker`

## Quick Start

### With Docker (recommended)

```bash
git clone https://github.com/EkanshAryanSinha/market-screener-api
cd market-screener-api
cp .env.example .env
docker-compose up --build
```

API available at `http://localhost:8000` · Docs at `http://localhost:8000/docs`

### Without Docker

```bash
# Requires PostgreSQL and Redis running locally
cp .env.example .env
# Edit .env with your DB/Redis URLs

python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

uvicorn app.main:app --reload
```

## API Usage

### Analyze a ticker

```bash
# US stock
curl http://localhost:8000/analyze/AAPL?period=3mo

# Indian stock (NSE)
curl http://localhost:8000/analyze/RELIANCE.NS?period=6mo
```

**Response:**
```json
{
  "ticker": "AAPL",
  "period": "3mo",
  "latest": {
    "price": 189.50,
    "rsi": 58.3,
    "macd": 1.24,
    "bb_upper": 195.0,
    "ema_20": 186.2,
    "sma_50": 181.0
  },
  "signals": {
    "rsi": "neutral",
    "macd": "bullish_crossover",
    "bb": "within_bands",
    "trend": "uptrend"
  },
  "series": { "rsi": [...], "close": [...], "macd": [...] },
  "dates": ["2024-03-01", ...]
}
```

### Screen multiple tickers

```bash
curl -X POST http://localhost:8000/screen/ \
  -H "Content-Type: application/json" \
  -d '{
    "tickers": ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META"],
    "rsi_min": 30,
    "rsi_max": 65,
    "trend": "uptrend",
    "macd_signal": "bullish"
  }'
```

**Response:**
```json
{
  "total_screened": 6,
  "passed": 3,
  "results": [
    { "ticker": "AAPL", "rsi": 58.3, "trend": "uptrend", "passed": true },
    { "ticker": "META", "rsi": 71.2, "trend": "uptrend", "passed": false },
    ...
  ]
}
```

### Create and track a portfolio

```bash
# Create portfolio
curl -X POST http://localhost:8000/portfolio/ \
  -H "Content-Type: application/json" \
  -d '{"name": "My Tech Portfolio"}'

# Add holding (portfolio_id=1)
curl -X POST http://localhost:8000/portfolio/1/holdings \
  -H "Content-Type: application/json" \
  -d '{"ticker": "AAPL", "quantity": 10, "avg_buy_price": 170.0}'

# Get portfolio with live P&L
curl http://localhost:8000/portfolio/1
```

## Running Tests

```bash
pytest tests/ -v
```

## Project Structure

```
market-screener-api/
├── app/
│   ├── main.py              # FastAPI app, middleware, startup
│   ├── config.py            # Pydantic settings from .env
│   ├── routers/
│   │   ├── analyze.py       # GET /analyze/{ticker}
│   │   ├── screen.py        # POST /screen
│   │   └── portfolio.py     # CRUD /portfolio
│   ├── services/
│   │   ├── market_data.py   # yfinance wrapper
│   │   ├── indicators.py    # RSI, MACD, BB computation
│   │   └── cache.py         # Redis layer
│   ├── models/
│   │   ├── database.py      # SQLAlchemy ORM models
│   │   └── schemas.py       # Pydantic request/response schemas
│   └── db/
│       └── session.py       # Async DB session factory
├── tests/
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## Deployment (Railway)

1. Push to GitHub
2. Connect repo to [Railway](https://railway.app)
3. Add PostgreSQL and Redis plugins from Railway dashboard
4. Set environment variables from `.env.example`
5. Deploy — Railway auto-detects the Dockerfile

---

**Author:** [Ekansh Aryan Sinha](https://linkedin.com/in/ekansh-aryan-sinha-9295b1225)
