"""
Constants and enumerations for Webull API.
"""

from enum import Enum


class TimeframeEnum(str, Enum):
    """Trading timeframes mapped to Webull Timespan."""
    
    M1 = "M1"   # 1 minute
    M5 = "M5"   # 5 minutes
    M15 = "M15" # 15 minutes
    M30 = "M30" # 30 minutes
    H1 = "H1"   # 1 hour
    H4 = "H4"   # 4 hours
    D1 = "D1"   # 1 day
    W1 = "W1"   # 1 week
    MN = "MN"   # 1 month
