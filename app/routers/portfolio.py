"""
/portfolio — CRUD for portfolios + real-time P&L calculation.

Endpoints:
  POST   /portfolio/                      Create portfolio
  GET    /portfolio/{id}                  Get portfolio with live P&L
  POST   /portfolio/{id}/holdings         Add holding
  DELETE /portfolio/{id}/holdings/{h_id}  Remove holding
  DELETE /portfolio/{id}                  Delete portfolio
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models.database import Holding, Portfolio
from app.models.schemas import HoldingCreate, HoldingResponse, PortfolioCreate, PortfolioResponse
from app.services.market_data import get_ticker_info

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.post("/", response_model=PortfolioResponse, status_code=201)
async def create_portfolio(
    body: PortfolioCreate,
    db: AsyncSession = Depends(get_db),
):
    portfolio = Portfolio(name=body.name)
    db.add(portfolio)
    await db.commit()
    await db.refresh(portfolio)
    return portfolio


@router.get("/{portfolio_id}", response_model=PortfolioResponse)
async def get_portfolio(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Returns portfolio with all holdings and live P&L fetched from market data.
    """
    result = await db.execute(
        select(Portfolio)
        .where(Portfolio.id == portfolio_id)
        .options(selectinload(Portfolio.holdings))
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found.")

    # Fetch live prices and compute P&L
    holding_responses = []
    total_invested = 0.0
    total_current = 0.0

    for h in portfolio.holdings:
        current_price = None
        pnl = None
        pnl_pct = None

        try:
            info = await get_ticker_info(h.ticker)
            current_price = info.get("price")
            if current_price:
                invested = h.quantity * h.avg_buy_price
                current = h.quantity * current_price
                pnl = current - invested
                pnl_pct = (pnl / invested) * 100 if invested else 0
                total_invested += invested
                total_current += current
        except Exception as e:
            logger.warning("Could not fetch live price for %s: %s", h.ticker, e)

        holding_responses.append(
            HoldingResponse(
                id=h.id,
                ticker=h.ticker,
                quantity=h.quantity,
                avg_buy_price=h.avg_buy_price,
                current_price=round(current_price, 2) if current_price else None,
                pnl=round(pnl, 2) if pnl is not None else None,
                pnl_pct=round(pnl_pct, 2) if pnl_pct is not None else None,
            )
        )

    total_pnl = total_current - total_invested if total_invested else None
    total_pnl_pct = (total_pnl / total_invested * 100) if total_invested else None

    return PortfolioResponse(
        id=portfolio.id,
        name=portfolio.name,
        created_at=portfolio.created_at,
        holdings=holding_responses,
        total_invested=round(total_invested, 2) if total_invested else None,
        total_current=round(total_current, 2) if total_current else None,
        total_pnl=round(total_pnl, 2) if total_pnl is not None else None,
        total_pnl_pct=round(total_pnl_pct, 2) if total_pnl_pct is not None else None,
    )


@router.post("/{portfolio_id}/holdings", response_model=HoldingResponse, status_code=201)
async def add_holding(
    portfolio_id: int,
    body: HoldingCreate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_id))
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found.")

    holding = Holding(
        portfolio_id=portfolio_id,
        ticker=body.ticker,
        quantity=body.quantity,
        avg_buy_price=body.avg_buy_price,
    )
    db.add(holding)
    await db.commit()
    await db.refresh(holding)
    return HoldingResponse(
        id=holding.id,
        ticker=holding.ticker,
        quantity=holding.quantity,
        avg_buy_price=holding.avg_buy_price,
    )


@router.delete("/{portfolio_id}/holdings/{holding_id}", status_code=204)
async def remove_holding(
    portfolio_id: int,
    holding_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Holding).where(
            Holding.id == holding_id,
            Holding.portfolio_id == portfolio_id,
        )
    )
    holding = result.scalar_one_or_none()
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found.")
    await db.delete(holding)
    await db.commit()


@router.delete("/{portfolio_id}", status_code=204)
async def delete_portfolio(
    portfolio_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_id))
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found.")
    await db.delete(portfolio)
    await db.commit()
