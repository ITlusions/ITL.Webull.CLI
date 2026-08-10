"""
ITL Webull Market Data API Client

Production-ready client for Webull HTTP historical data and MQTT streaming.
"""

__version__ = "0.1.0"

from .client import (
    WebullAccountClient,
    WebullHistoricalClient,
    WebullMarketFeed,
    WebullStreamingClient,
)
from .constants import TimeframeEnum
from .models import (
    AccountBalance,
    AccountSummary,
    CandleData,
    FundamentalsData,
    Order,
    Position,
    QuoteData,
    TechnicalIndicators,
    TickData,
    VolumeGaugeReading,
)
from .technicals import TechnicalAnalysis
from .volume_gauge import VolumeGaugeCalculator

__all__ = [
    # Version
    "__version__",
    # Clients
    "WebullHistoricalClient",
    "WebullStreamingClient",
    "WebullMarketFeed",
    "WebullAccountClient",
    # Models
    "CandleData",
    "QuoteData",
    "TickData",
    "FundamentalsData",
    "TechnicalIndicators",
    "VolumeGaugeReading",
    "AccountSummary",
    "AccountBalance",
    "Position",
    "Order",
    # Analysis
    "TechnicalAnalysis",
    "VolumeGaugeCalculator",
    # Constants
    "TimeframeEnum",
]
