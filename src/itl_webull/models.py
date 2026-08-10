"""
Data models for Webull market data.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from .constants import TimeframeEnum


class QuoteData(BaseModel):
    """Real-time or snapshot quote data."""
    
    symbol: str
    timestamp: datetime
    price: float = Field(gt=0)
    bid: float = Field(gt=0)
    ask: float = Field(gt=0)
    bid_size: int = Field(ge=0)
    ask_size: int = Field(ge=0)
    volume: int = Field(ge=0)
    last_volume: int = Field(ge=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    open: float = Field(gt=0)
    preClose: float = Field(gt=0)

    # Pre-market / after-hours (extend_hour_required=True)
    extend_hour_price: Optional[float] = None
    extend_hour_high: Optional[float] = None
    extend_hour_low: Optional[float] = None
    extend_hour_change: Optional[float] = None
    extend_hour_change_ratio: Optional[float] = None
    extend_hour_volume: Optional[int] = None
    extend_hour_timestamp: Optional[datetime] = None

    # Overnight session (overnight_required=True)
    overnight_price: Optional[float] = None
    overnight_high: Optional[float] = None
    overnight_low: Optional[float] = None
    overnight_change: Optional[float] = None
    overnight_change_ratio: Optional[float] = None
    overnight_volume: Optional[int] = None
    overnight_bid: Optional[float] = None
    overnight_ask: Optional[float] = None
    overnight_timestamp: Optional[datetime] = None


class CandleData(BaseModel):
    """OHLCV bar data."""
    
    symbol: str
    timestamp: datetime
    timeframe: TimeframeEnum
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    volume: int = Field(ge=0)
    vwap: Optional[float] = Field(None, gt=0)
    count: Optional[int] = Field(None, ge=0)


class TickData(BaseModel):
    """Individual tick/trade data."""
    
    symbol: str
    timestamp: datetime
    price: float = Field(gt=0)
    size: int = Field(gt=0)
    side: str  # "BUY", "SELL", "UNKNOWN"


class FundamentalsData(BaseModel):
    """Fundamental valuation metrics for a symbol."""

    symbol: str
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    ps_ratio: Optional[float] = None
    market_value: Optional[float] = None
    neg_market_value: Optional[float] = None
    dividend_yield: Optional[float] = None
    total_shares: Optional[int] = None
    outstanding_shares: Optional[int] = None
    week52_high: Optional[float] = None
    week52_low: Optional[float] = None
    turnover: Optional[float] = None
    eps: Optional[float] = None
    eps_ttm: Optional[float] = None
    bps: Optional[float] = None


class AnalystData(BaseModel):
    """Analyst target price and rating consensus for a symbol."""

    symbol: str
    currency: Optional[str] = None
    effective_start_date: Optional[datetime] = None

    # Target price (from /instrument/analyst/target-price)
    target_price_mean: Optional[float] = None
    target_price_low: Optional[float] = None
    target_price_high: Optional[float] = None
    target_price_median: Optional[float] = None

    # Rating consensus (from /instrument/analyst/rating)
    analyst_count: Optional[int] = None
    rating_strong_buy: Optional[int] = None
    rating_buy: Optional[int] = None
    rating_hold: Optional[int] = None
    rating_sell: Optional[int] = None
    rating_under_perform: Optional[int] = None


class TechnicalIndicators(BaseModel):
    """Computed technical indicators for a symbol over a bar series."""

    symbol: str
    timeframe: TimeframeEnum
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    ema_12: Optional[float] = None
    ema_26: Optional[float] = None
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None


class VolumeGaugeReading(BaseModel):
    """
    Speedometer-style reading of whether today's trading volume is pacing
    fast enough (vs. the recent 5-day / 20-day average daily volume) to
    sustain a move ("does it have the volume needed to rise?").

    Can be produced from a single HTTP snapshot (WebullMarketFeed.get_volume_gauge)
    or continuously from live MQTT ticks (WebullStreamingClient.track_volume_gauge).
    """

    symbol: str
    timestamp: datetime
    current_volume: int = Field(ge=0)
    avg_volume_5d: Optional[float] = None
    avg_volume_20d: Optional[float] = None
    session_elapsed_pct: float = Field(ge=0, le=100)
    projected_full_day_volume: int = Field(ge=0)
    pace_ratio_5d: Optional[float] = None
    pace_ratio_20d: Optional[float] = None
    gauge_pct: float = Field(ge=0)
    zone: str  # "low" | "normal" | "high" | "extreme"
    needle_degrees: float
    volume_needed_5d: Optional[int] = None
    volume_needed_20d: Optional[int] = None
    # Optional arbitrary/custom baseline window (e.g. 10d, 30d, 60d) requested
    # via the `--period` CLI flag or `custom_period` argument to `compute()`.
    custom_period_days: Optional[int] = None
    avg_volume_custom: Optional[float] = None
    pace_ratio_custom: Optional[float] = None
    volume_needed_custom: Optional[int] = None


class AccountSummary(BaseModel):
    """Basic account identity, returned by the account list endpoint."""

    account_id: str
    account_type: Optional[str] = None
    currency: Optional[str] = None
    status: Optional[str] = None
    raw: dict = Field(default_factory=dict, description="Full unparsed API response for this account")


class AccountBalance(BaseModel):
    """Account balance / equity snapshot. Read-only, no trading fields."""

    account_id: str
    currency: Optional[str] = None
    net_liquidation: Optional[float] = None
    total_cash: Optional[float] = None
    total_market_value: Optional[float] = None
    buying_power: Optional[float] = None
    unrealized_pnl: Optional[float] = None
    realized_pnl: Optional[float] = None
    raw: dict = Field(default_factory=dict, description="Full unparsed API response")


class Position(BaseModel):
    """A single open position held in an account. Read-only."""

    account_id: str
    symbol: str
    instrument_id: Optional[str] = None
    quantity: Optional[float] = None
    cost_price: Optional[float] = None
    last_price: Optional[float] = None
    market_value: Optional[float] = None
    unrealized_pnl: Optional[float] = None
    unrealized_pnl_ratio: Optional[float] = None
    currency: Optional[str] = None
    raw: dict = Field(default_factory=dict, description="Full unparsed API response for this position")


class Order(BaseModel):
    """A single order (open or historical). Read-only, no order placement/modification."""

    account_id: str
    client_order_id: str
    order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    status: Optional[str] = None
    order_type: Optional[str] = None
    time_in_force: Optional[str] = None
    total_quantity: Optional[float] = None
    filled_quantity: Optional[float] = None
    filled_price: Optional[float] = None
    limit_price: Optional[float] = None
    stop_price: Optional[float] = None
    place_time: Optional[datetime] = None
    filled_time: Optional[datetime] = None
    raw: dict = Field(default_factory=dict, description="Full unparsed API response for this order")
