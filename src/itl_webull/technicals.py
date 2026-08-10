"""
Technical indicator calculations over CandleData series.
"""

from typing import Optional

from .constants import TimeframeEnum
from .models import CandleData, TechnicalIndicators


class TechnicalAnalysis:
    """Computes technical indicators from a list of CandleData bars.

    Bars must be in chronological order (oldest first).
    """

    def __init__(self, bars: list[CandleData]):
        self.bars = bars
        self.closes = [b.close for b in bars]

    @staticmethod
    def sma(values: list[float], period: int) -> Optional[float]:
        if len(values) < period:
            return None
        return sum(values[-period:]) / period

    @staticmethod
    def ema_series(values: list[float], period: int) -> list[float]:
        if len(values) < period:
            return []
        multiplier = 2 / (period + 1)
        ema = [sum(values[:period]) / period]
        for price in values[period:]:
            ema.append((price - ema[-1]) * multiplier + ema[-1])
        return ema

    def ema(self, period: int) -> Optional[float]:
        series = self.ema_series(self.closes, period)
        return series[-1] if series else None

    def rsi(self, period: int = 14) -> Optional[float]:
        if len(self.closes) < period + 1:
            return None

        gains = []
        losses = []
        for i in range(1, len(self.closes)):
            delta = self.closes[i] - self.closes[i - 1]
            gains.append(max(delta, 0.0))
            losses.append(max(-delta, 0.0))

        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period

        for i in range(period, len(gains)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period

        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    def macd(
        self, fast: int = 12, slow: int = 26, signal: int = 9
    ) -> tuple[Optional[float], Optional[float], Optional[float]]:
        fast_ema = self.ema_series(self.closes, fast)
        slow_ema = self.ema_series(self.closes, slow)
        if not fast_ema or not slow_ema:
            return None, None, None

        offset = len(fast_ema) - len(slow_ema)
        macd_line = [
            fast_ema[i + offset] - slow_ema[i] for i in range(len(slow_ema))
        ]
        if len(macd_line) < signal:
            return macd_line[-1] if macd_line else None, None, None

        signal_series = self.ema_series(macd_line, signal)
        macd_value = macd_line[-1]
        signal_value = signal_series[-1] if signal_series else None
        histogram = (
            macd_value - signal_value if signal_value is not None else None
        )
        return macd_value, signal_value, histogram

    def compute(self, symbol: str, timeframe: TimeframeEnum) -> TechnicalIndicators:
        macd_value, macd_signal, macd_hist = self.macd()
        return TechnicalIndicators(
            symbol=symbol,
            timeframe=timeframe,
            sma_20=self.sma(self.closes, 20),
            sma_50=self.sma(self.closes, 50),
            sma_200=self.sma(self.closes, 200),
            ema_12=self.ema(12),
            ema_26=self.ema(26),
            rsi_14=self.rsi(14),
            macd=macd_value,
            macd_signal=macd_signal,
            macd_histogram=macd_hist,
        )
