"""
Volume "speedometer" gauge: compares today's trading volume pace against
the recent 5-day / 20-day average daily volume, to answer the question
"does this symbol have the volume needed to sustain a move today?"

Baseline (5d/20d average volume) comes from historical daily (D1) bars.
The live reading (current_volume) can come from a single HTTP snapshot
or, for a continuously updating gauge, from streaming MQTT quote/snapshot
ticks (see WebullStreamingClient.track_volume_gauge).
"""

from datetime import datetime, time
from typing import Optional
from zoneinfo import ZoneInfo

from .models import CandleData, VolumeGaugeReading

_MARKET_TZ = ZoneInfo("America/New_York")
_MARKET_OPEN = time(9, 30)
_MARKET_CLOSE = time(16, 0)


def session_elapsed_fraction(now: Optional[datetime] = None) -> float:
    """
    Fraction (0.0-1.0) of the US regular trading session (9:30-16:00 ET)
    that has elapsed as of `now` (defaults to the current time).
    Returns 0.0 before the open and 1.0 at/after the close.
    """
    if now is None:
        now = datetime.now(_MARKET_TZ)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=_MARKET_TZ)
    else:
        now = now.astimezone(_MARKET_TZ)

    open_dt = now.replace(
        hour=_MARKET_OPEN.hour, minute=_MARKET_OPEN.minute, second=0, microsecond=0
    )
    close_dt = now.replace(
        hour=_MARKET_CLOSE.hour, minute=_MARKET_CLOSE.minute, second=0, microsecond=0
    )

    if now <= open_dt:
        return 0.0
    if now >= close_dt:
        return 1.0

    total = (close_dt - open_dt).total_seconds()
    elapsed = (now - open_dt).total_seconds()
    return max(0.0, min(1.0, elapsed / total))


class VolumeGaugeCalculator:
    """
    Computes a speedometer-style VolumeGaugeReading from a baseline of
    daily (D1) bars plus a live volume figure.

    Usage:
        daily_bars = await historical_client.get_bars(symbol, TimeframeEnum.D1, days=25, limit=25)
        gauge = VolumeGaugeCalculator(daily_bars)
        reading = gauge.compute(symbol, current_volume=snapshot.volume)
    """

    # Needle sweep range for a classic speedometer dial.
    MIN_DEGREES = -120.0
    MAX_DEGREES = 120.0
    # gauge_pct at/above this maps to the needle's max degrees.
    GAUGE_PCT_CAP = 200.0

    def __init__(self, daily_bars: list[CandleData]):
        """
        Args:
            daily_bars: D1 CandleData bars, ascending by timestamp. Only the
                most recent 5 and 20 entries are used for the two baselines
                (fewer than 20 bars degrades gracefully to a 5-day-only gauge).
        """
        self.daily_bars = daily_bars

    @staticmethod
    def _avg_volume(bars: list[CandleData], period: int) -> Optional[float]:
        if not bars:
            return None
        window = bars[-period:]
        if not window:
            return None
        return sum(b.volume for b in window) / len(window)

    def baseline(self) -> tuple[Optional[float], Optional[float]]:
        """Returns (avg_volume_5d, avg_volume_20d)."""
        return (
            self._avg_volume(self.daily_bars, 5),
            self._avg_volume(self.daily_bars, 20),
        )

    def compute(
        self,
        symbol: str,
        current_volume: int,
        now: Optional[datetime] = None,
        custom_period_days: Optional[int] = None,
    ) -> VolumeGaugeReading:
        """
        Compute a gauge reading for `current_volume` (cumulative volume so
        far in today's session) against the 5d/20d baselines (always
        computed). Optionally also compute a third baseline over an
        arbitrary lookback window via `custom_period_days` (e.g. 10, 30, 60)
        for a longer/custom timespan check, without replacing the fixed
        5d/20d figures.
        """
        avg_5d, avg_20d = self.baseline()
        elapsed = session_elapsed_fraction(now)
        # Guard against division blow-up right at/near the open.
        safe_elapsed = max(elapsed, 0.01)
        projected_full_day = current_volume / safe_elapsed

        pace_ratio_5d = (projected_full_day / avg_5d) if avg_5d else None
        pace_ratio_20d = (projected_full_day / avg_20d) if avg_20d else None

        avg_custom: Optional[float] = None
        pace_ratio_custom: Optional[float] = None
        volume_needed_custom: Optional[int] = None
        if custom_period_days:
            avg_custom = self._avg_volume(self.daily_bars, custom_period_days)
            if avg_custom:
                pace_ratio_custom = projected_full_day / avg_custom
                volume_needed_custom = max(
                    0, int(avg_custom * safe_elapsed) - current_volume
                )

        # Prefer the more stable 20-day baseline; fall back to 5-day.
        primary_ratio = pace_ratio_20d if pace_ratio_20d is not None else pace_ratio_5d
        gauge_pct = round((primary_ratio or 0.0) * 100, 1)

        volume_needed_5d = (
            max(0, int(avg_5d * safe_elapsed) - current_volume) if avg_5d else None
        )
        volume_needed_20d = (
            max(0, int(avg_20d * safe_elapsed) - current_volume) if avg_20d else None
        )

        return VolumeGaugeReading(
            symbol=symbol,
            timestamp=now or datetime.now(_MARKET_TZ).replace(tzinfo=None),
            current_volume=current_volume,
            avg_volume_5d=avg_5d,
            avg_volume_20d=avg_20d,
            session_elapsed_pct=round(elapsed * 100, 1),
            projected_full_day_volume=int(projected_full_day),
            pace_ratio_5d=round(pace_ratio_5d, 3) if pace_ratio_5d is not None else None,
            pace_ratio_20d=round(pace_ratio_20d, 3) if pace_ratio_20d is not None else None,
            gauge_pct=gauge_pct,
            zone=self._zone_for(gauge_pct),
            needle_degrees=self._needle_degrees(gauge_pct),
            volume_needed_5d=volume_needed_5d,
            volume_needed_20d=volume_needed_20d,
            custom_period_days=custom_period_days if avg_custom is not None else None,
            avg_volume_custom=avg_custom,
            pace_ratio_custom=(
                round(pace_ratio_custom, 3) if pace_ratio_custom is not None else None
            ),
            volume_needed_custom=volume_needed_custom,
        )


    @staticmethod
    def _zone_for(gauge_pct: float) -> str:
        if gauge_pct < 50:
            return "low"
        if gauge_pct < 100:
            return "normal"
        if gauge_pct < 150:
            return "high"
        return "extreme"

    @classmethod
    def _needle_degrees(cls, gauge_pct: float) -> float:
        clamped = max(0.0, min(cls.GAUGE_PCT_CAP, gauge_pct))
        span = cls.MAX_DEGREES - cls.MIN_DEGREES
        return round(cls.MIN_DEGREES + (clamped / cls.GAUGE_PCT_CAP) * span, 1)
