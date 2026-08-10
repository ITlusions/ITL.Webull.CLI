"""
Webull Market Data CLI

Symbol/timeframe-agnostic command line tool for fetching quotes and
historical bars via the itl_webull client.

Usage:
    webull quote AAPL TSLA MSFT
    webull quote AAPL --format json
    webull bars AAPL --timeframe M5 --limit 20
    webull bars AAPL --timeframe D1 --days 30 --format csv
"""

import argparse
import asyncio
import csv
import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional

from .client import WebullAccountClient, WebullHistoricalClient
from .constants import TimeframeEnum
from .models import (
    AccountBalance,
    AccountSummary,
    AnalystData,
    CandleData,
    FundamentalsData,
    Order,
    Position,
    QuoteData,
    TechnicalIndicators,
    VolumeGaugeReading,
)
from .technicals import TechnicalAnalysis
from .volume_gauge import VolumeGaugeCalculator

def _silence_sdk_logging() -> None:
    """
    The Webull SDK auto-configures a stdout StreamHandler on the
    'webull.core' logger with an explicit DEBUG level as soon as a
    DataClient is constructed (see ApiClient.set_stream_logger /
    set_file_logger, called synchronously from DataClient.__init__,
    which also triggers an immediate token-creation call that logs
    before we'd get a chance to reconfigure anything afterwards).

    We must patch ApiClient's logger-setup methods to no-ops *before*
    any client is constructed to prevent the handler from ever being
    attached.
    """
    from webull.core.client import ApiClient

    ApiClient.set_stream_logger = lambda self, *a, **k: None
    ApiClient.set_file_logger = lambda self, *a, **k: None

    logging.getLogger("webull").setLevel(logging.WARNING)
    logging.getLogger("webull.core").setLevel(logging.WARNING)
    logging.getLogger("webull").setLevel(logging.WARNING)

OutputFormat = str  # "table" | "json" | "csv"


def _emit_json(command: str, data, errors: Optional[list[str]] = None) -> None:
    """
    Print a single, machine-friendly JSON envelope to stdout.

    Shape is stable across all commands so LLM/agent consumers can rely on
    it without per-command branching:
        {
          "status": "ok" | "partial" | "error",
          "command": "quote" | "bars" | "fundamentals" | "technicals",
          "data": <payload or null>,
          "errors": ["..."]
        }
    Nothing else is written to stdout in JSON mode; diagnostics go to stderr.
    """
    errors = errors or []
    if data is None or (isinstance(data, list) and not data):
        status = "error"
    elif errors:
        status = "partial"
    else:
        status = "ok"
    envelope = {
        "status": status,
        "command": command,
        "data": data,
        "errors": errors,
    }
    print(json.dumps(envelope, indent=2, default=str))


class WebullCredentials:
    """Resolves Webull credentials from CLI args, environment, or .env file."""

    def __init__(self, env_path: Optional[Path] = None):
        self.env_path = env_path or Path.cwd() / ".env"

    def load(self) -> None:
        if not self.env_path.exists():
            return
        for line in self.env_path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

    def resolve(
        self,
        app_key: Optional[str],
        app_secret: Optional[str],
        region: Optional[str],
    ) -> tuple[str, str, str]:
        self.load()

        app_key = app_key or os.getenv("WEBULL_APP_KEY", "")
        app_secret = app_secret or os.getenv("WEBULL_APP_SECRET", "")
        region = (region or os.getenv("WEBULL_REGION", "eu")).lower()

        if not app_key or not app_secret:
            raise SystemExit(
                "Missing credentials. Provide --app-key/--app-secret, "
                "set WEBULL_APP_KEY/WEBULL_APP_SECRET env vars, or add a .env file."
            )
        if region not in ("eu", "us"):
            raise SystemExit(f"Invalid region '{region}'. Use 'eu' or 'us'.")

        return app_key, app_secret, region


class WebullCLI:
    """Command handlers for the Webull market data CLI."""

    def __init__(self, client: WebullHistoricalClient, output_format: OutputFormat = "json"):
        self.client = client
        self.output_format = output_format

    async def quote(
        self,
        symbols: list[str],
        extend_hours: bool = False,
        overnight: bool = False,
    ) -> int:
        results = await self.client.get_batch_snapshots(
            symbols, extend_hours=extend_hours, overnight=overnight
        )
        rows = []
        errors = []
        for symbol in symbols:
            q = results.get(symbol)
            if q is None:
                errors.append(f"No data for {symbol}")
                continue
            rows.append(q)

        if self.output_format == "json":
            payload = [json.loads(q.model_dump_json()) for q in rows] if rows else None
            _emit_json("quote", payload, errors)
        elif self.output_format == "csv":
            self._print_errors(errors)
            if rows:
                self._print_quotes_csv(rows)
        else:
            self._print_errors(errors)
            if rows:
                self._print_quotes_table(rows)
        return 0 if rows else 1

    async def bars(
        self,
        symbol: str,
        timeframe: TimeframeEnum,
        days: int,
        limit: int,
    ) -> int:
        candles = await self.client.get_bars(symbol, timeframe, days=days, limit=limit)
        if not candles:
            errors = [f"No bar data for {symbol}"]
            if self.output_format == "json":
                _emit_json("bars", None, errors)
            else:
                self._print_errors(errors)
            return 1

        if self.output_format == "json":
            payload = {
                "symbol": symbol,
                "timeframe": timeframe.value,
                "count": len(candles),
                "bars": [json.loads(c.model_dump_json()) for c in candles],
            }
            _emit_json("bars", payload)
        elif self.output_format == "csv":
            self._print_bars_csv(candles)
        else:
            self._print_bars_table(symbol, timeframe, candles)
        return 0

    async def fundamentals(self, symbols: list[str]) -> int:
        rows: list[FundamentalsData] = []
        errors: list[str] = []
        for symbol in symbols:
            data = await self.client.get_fundamentals(symbol)
            if data:
                rows.append(data)
            else:
                errors.append(f"No fundamentals data for {symbol}")

        if self.output_format == "json":
            payload = [json.loads(r.model_dump_json()) for r in rows] if rows else None
            _emit_json("fundamentals", payload, errors)
        elif self.output_format == "csv":
            self._print_errors(errors)
            if rows:
                self._print_fundamentals_csv(rows)
        else:
            self._print_errors(errors)
            if rows:
                self._print_fundamentals_table(rows)
        return 0 if rows else 1

    async def analyst(self, symbols: list[str]) -> int:
        rows: list[AnalystData] = []
        errors: list[str] = []
        for symbol in symbols:
            data = await self.client.get_analyst_data(symbol)
            if data:
                rows.append(data)
            else:
                errors.append(f"No analyst data for {symbol}")

        if self.output_format == "json":
            payload = [json.loads(r.model_dump_json()) for r in rows] if rows else None
            _emit_json("analyst", payload, errors)
        elif self.output_format == "csv":
            self._print_errors(errors)
            if rows:
                self._print_analyst_csv(rows)
        else:
            self._print_errors(errors)
            if rows:
                self._print_analyst_table(rows)
        return 0 if rows else 1

    async def accounts(self, account_client: WebullAccountClient) -> int:
        rows = await account_client.get_accounts()
        if self.output_format == "json":
            payload = [json.loads(a.model_dump_json()) for a in rows] if rows else None
            errors = [] if rows else ["No accounts returned for these credentials"]
            _emit_json("accounts", payload, errors)
        elif self.output_format == "csv":
            if rows:
                self._print_accounts_csv(rows)
        else:
            if rows:
                self._print_accounts_table(rows)
            else:
                self._print_errors(["No accounts returned for these credentials"])
        return 0 if rows else 1

    async def balance(self, account_client: WebullAccountClient, account_id: str) -> int:
        row = await account_client.get_balance(account_id)
        if row is None:
            errors = [f"No balance data for account {account_id}"]
            if self.output_format == "json":
                _emit_json("balance", None, errors)
            else:
                self._print_errors(errors)
            return 1

        if self.output_format == "json":
            _emit_json("balance", json.loads(row.model_dump_json()))
        elif self.output_format == "csv":
            writer = csv.writer(sys.stdout)
            data = row.model_dump()
            writer.writerow(list(data.keys()))
            writer.writerow(list(data.values()))
        else:
            self._print_balance_table(row)
        return 0

    async def positions(self, account_client: WebullAccountClient, account_id: str) -> int:
        rows = await account_client.get_positions(account_id)
        if self.output_format == "json":
            payload = [json.loads(p.model_dump_json()) for p in rows] if rows else []
            _emit_json("positions", payload)
        elif self.output_format == "csv":
            if rows:
                self._print_positions_csv(rows)
        else:
            self._print_positions_table(rows, account_id)
        return 0

    async def orders(
        self,
        account_client: WebullAccountClient,
        account_id: str,
        status: str,
        page_size: Optional[int],
        start_date: Optional[str],
        end_date: Optional[str],
        last_client_order_id: Optional[str] = None,
    ) -> int:
        if status == "open":
            rows = await account_client.get_open_orders(account_id, page_size=page_size)
        else:
            rows = await account_client.get_order_history(
                account_id,
                start_date=start_date,
                end_date=end_date,
                page_size=page_size,
                last_client_order_id=last_client_order_id,
            )

        if self.output_format == "json":
            payload = [json.loads(o.model_dump_json()) for o in rows] if rows else []
            _emit_json("orders", payload)
        elif self.output_format == "csv":
            if rows:
                self._print_orders_csv(rows)
        else:
            self._print_orders_table(rows, account_id, status)
        return 0

    async def technicals(
        self,
        symbol: str,
        timeframe: TimeframeEnum,
        days: int,
        limit: int,
    ) -> int:
        candles = await self.client.get_bars(symbol, timeframe, days=days, limit=limit)
        if not candles:
            errors = [f"No bar data for {symbol}"]
            if self.output_format == "json":
                _emit_json("technicals", None, errors)
            else:
                self._print_errors(errors)
            return 1

        indicators = TechnicalAnalysis(candles).compute(symbol, timeframe)

        if self.output_format == "json":
            _emit_json("technicals", json.loads(indicators.model_dump_json()))
        elif self.output_format == "csv":
            writer = csv.writer(sys.stdout)
            data = indicators.model_dump()
            writer.writerow(list(data.keys()))
            writer.writerow(list(data.values()))
        else:
            self._print_technicals_table(indicators)
        return 0
    
    async def volume_gauge(
        self, symbol: str, days: int, period: Optional[int] = None
    ) -> int:
        # Always fetch enough bars for the fixed 5d/20d baselines, plus any
        # longer/custom --period window the caller asked for.
        fetch_days = max(days, period or 0)
        daily_bars = await self.client.get_bars(
            symbol, TimeframeEnum.D1, days=fetch_days, limit=fetch_days
        )
        snapshot = await self.client.get_snapshot(symbol)
        if not daily_bars or not snapshot:
            errors = [f"No bar/snapshot data for {symbol}"]
            if self.output_format == "json":
                _emit_json("volume-gauge", None, errors)
            else:
                self._print_errors(errors)
            return 1
        
        reading = VolumeGaugeCalculator(daily_bars).compute(
            symbol, snapshot.volume, custom_period_days=period
        )
        
        if self.output_format == "json":
            _emit_json("volume-gauge", json.loads(reading.model_dump_json()))
        elif self.output_format == "csv":
            writer = csv.writer(sys.stdout)
            data = reading.model_dump()
            writer.writerow(list(data.keys()))
            writer.writerow(list(data.values()))
        else:
            self._print_volume_gauge_table(reading)
        return 0


    @staticmethod
    def _print_errors(errors: list[str]) -> None:
        for err in errors:
            print(f"[warn] {err}", file=sys.stderr)

    @staticmethod
    def _print_accounts_table(rows: list[AccountSummary]) -> None:
        print(f"\n{'AccountId':<20} {'Type':<12} {'Currency':<10} {'Status':<10}")
        print("-" * 54)
        for a in rows:
            print(
                f"{a.account_id:<20} {a.account_type or 'NA':<12} "
                f"{a.currency or 'NA':<10} {a.status or 'NA':<10}"
            )
        print()

    @staticmethod
    def _print_accounts_csv(rows: list[AccountSummary]) -> None:
        writer = csv.writer(sys.stdout)
        writer.writerow(["account_id", "account_type", "currency", "status"])
        for a in rows:
            writer.writerow([a.account_id, a.account_type, a.currency, a.status])

    @staticmethod
    def _print_balance_table(row: AccountBalance) -> None:
        print(f"\nAccount {row.account_id} - Balance ({row.currency or 'NA'})")
        print("-" * 44)
        for label, value in [
            ("Net Liquidation", row.net_liquidation),
            ("Total Cash", row.total_cash),
            ("Total Market Value", row.total_market_value),
            ("Buying Power", row.buying_power),
            ("Unrealized P/L", row.unrealized_pnl),
            ("Realized P/L", row.realized_pnl),
        ]:
            display = f"{value:,.2f}" if value is not None else "NA"
            print(f"{label:<20} {display:>16}")
        print()

    @staticmethod
    def _print_positions_table(rows: list[Position], account_id: str) -> None:
        print(f"\nAccount {account_id} - {len(rows)} position(s)")
        print(
            f"{'Symbol':<8} {'Qty':>10} {'CostPrice':>12} {'LastPrice':>12} "
            f"{'MktValue':>14} {'UnrealPnL':>12}"
        )
        print("-" * 72)
        for p in rows:
            print(
                f"{p.symbol:<8} "
                f"{p.quantity if p.quantity is not None else 'NA':>10} "
                f"{p.cost_price if p.cost_price is not None else 'NA':>12} "
                f"{p.last_price if p.last_price is not None else 'NA':>12} "
                f"{p.market_value if p.market_value is not None else 'NA':>14} "
                f"{p.unrealized_pnl if p.unrealized_pnl is not None else 'NA':>12}"
            )
        print()

    @staticmethod
    def _print_positions_csv(rows: list[Position]) -> None:
        writer = csv.writer(sys.stdout)
        writer.writerow(list(rows[0].model_dump().keys()))
        for p in rows:
            writer.writerow(list(p.model_dump().values()))

    @staticmethod
    def _print_orders_table(rows: list[Order], account_id: str, status: str) -> None:
        print(f"\nAccount {account_id} - {len(rows)} {status} order(s)")
        print(
            f"{'Symbol':<8} {'Side':<6} {'Status':<14} {'Type':<10} "
            f"{'Qty':>8} {'Filled':>8} {'LimitPx':>10} {'PlacedAt':<25}"
        )
        print("-" * 92)
        for o in rows:
            print(
                f"{o.symbol or 'NA':<8} {o.side or 'NA':<6} {o.status or 'NA':<14} "
                f"{o.order_type or 'NA':<10} "
                f"{o.total_quantity if o.total_quantity is not None else 'NA':>8} "
                f"{o.filled_quantity if o.filled_quantity is not None else 'NA':>8} "
                f"{o.limit_price if o.limit_price is not None else 'NA':>10} "
                f"{o.place_time.isoformat() if o.place_time else 'NA':<25}"
            )
        print()

    @staticmethod
    def _print_orders_csv(rows: list[Order]) -> None:
        writer = csv.writer(sys.stdout)
        writer.writerow(list(rows[0].model_dump().keys()))
        for o in rows:
            writer.writerow(list(o.model_dump().values()))

    @staticmethod
    def _print_fundamentals_table(rows: list[FundamentalsData]) -> None:
        print(
            f"\n{'Symbol':<8} {'P/E':>8} {'P/B':>8} {'EPS':>8} "
            f"{'MktCap':>16} {'52wHigh':>10} {'52wLow':>10}"
        )
        print("-" * 72)
        for r in rows:
            print(
                f"{r.symbol:<8} "
                f"{r.pe_ratio if r.pe_ratio is not None else 'NA':>8} "
                f"{r.pb_ratio if r.pb_ratio is not None else 'NA':>8} "
                f"{r.eps if r.eps is not None else 'NA':>8} "
                f"{r.market_value if r.market_value is not None else 'NA':>16,.0f} "
                f"{r.week52_high if r.week52_high is not None else 'NA':>10} "
                f"{r.week52_low if r.week52_low is not None else 'NA':>10}"
            )
        print()

    @staticmethod
    def _print_fundamentals_json(rows: list[FundamentalsData]) -> None:
        payload = [json.loads(r.model_dump_json()) for r in rows]
        print(json.dumps(payload, indent=2, default=str))

    @staticmethod
    def _print_fundamentals_csv(rows: list[FundamentalsData]) -> None:
        writer = csv.writer(sys.stdout)
        writer.writerow(list(rows[0].model_dump().keys()))
        for r in rows:
            writer.writerow(list(r.model_dump().values()))

    @staticmethod
    def _print_analyst_table(rows: list[AnalystData]) -> None:
        print(
            f"\n{'Symbol':<8} {'#Analysts':>10} {'Mean':>8} {'Low':>8} {'High':>8} "
            f"{'SBuy':>5} {'Buy':>5} {'Hold':>5} {'Sell':>5} {'UPerf':>6}"
        )
        print("-" * 78)
        for r in rows:
            print(
                f"{r.symbol:<8} "
                f"{r.analyst_count if r.analyst_count is not None else 'NA':>10} "
                f"{r.target_price_mean if r.target_price_mean is not None else 'NA':>8} "
                f"{r.target_price_low if r.target_price_low is not None else 'NA':>8} "
                f"{r.target_price_high if r.target_price_high is not None else 'NA':>8} "
                f"{r.rating_strong_buy if r.rating_strong_buy is not None else 'NA':>5} "
                f"{r.rating_buy if r.rating_buy is not None else 'NA':>5} "
                f"{r.rating_hold if r.rating_hold is not None else 'NA':>5} "
                f"{r.rating_sell if r.rating_sell is not None else 'NA':>5} "
                f"{r.rating_under_perform if r.rating_under_perform is not None else 'NA':>6}"
            )
        print()

    @staticmethod
    def _print_analyst_csv(rows: list[AnalystData]) -> None:
        writer = csv.writer(sys.stdout)
        writer.writerow(list(rows[0].model_dump().keys()))
        for r in rows:
            writer.writerow(list(r.model_dump().values()))

    @staticmethod
    def _print_technicals_table(indicators: TechnicalIndicators) -> None:
        print(f"\n{indicators.symbol} ({indicators.timeframe.value}) - Technical Indicators")
        print("-" * 44)
        for label, value in [
            ("SMA 20", indicators.sma_20),
            ("SMA 50", indicators.sma_50),
            ("SMA 200", indicators.sma_200),
            ("EMA 12", indicators.ema_12),
            ("EMA 26", indicators.ema_26),
            ("RSI 14", indicators.rsi_14),
            ("MACD", indicators.macd),
            ("MACD Signal", indicators.macd_signal),
            ("MACD Histogram", indicators.macd_histogram),
        ]:
            display = f"{value:.4f}" if value is not None else "NA"
            print(f"{label:<16} {display:>12}")
        print()

    @staticmethod
    def _print_volume_gauge_table(reading: VolumeGaugeReading) -> None:
        bar_width = 40
        filled = int(min(reading.gauge_pct, 200) / 200 * bar_width)
        bar = "#" * filled + "-" * (bar_width - filled)
        zone_label = {
            "low": "LOW (cold)",
            "normal": "NORMAL",
            "high": "HIGH",
            "extreme": "EXTREME (breakout pace)",
        }.get(reading.zone, reading.zone)

        print(f"\nVolume Gauge: {reading.symbol}")
        print(f"  [{bar}] {reading.gauge_pct}%  -> {zone_label}")
        print(f"  Needle: {reading.needle_degrees} deg  |  Session elapsed: {reading.session_elapsed_pct}%")
        print(f"  Current volume:            {reading.current_volume:,}")
        print(f"  Projected full-day volume: {reading.projected_full_day_volume:,}")
        if reading.avg_volume_5d is not None:
            print(
                f"  5d avg volume:             {int(reading.avg_volume_5d):,}"
                f"  (pace ratio: {reading.pace_ratio_5d})"
            )
        if reading.avg_volume_20d is not None:
            print(
                f"  20d avg volume:            {int(reading.avg_volume_20d):,}"
                f"  (pace ratio: {reading.pace_ratio_20d})"
            )
        if reading.custom_period_days and reading.avg_volume_custom is not None:
            print(
                f"  {reading.custom_period_days}d avg volume:"
                f"{' ' * max(1, 12 - len(str(reading.custom_period_days)))}"
                f"{int(reading.avg_volume_custom):,}"
                f"  (pace ratio: {reading.pace_ratio_custom})"
            )
        if reading.volume_needed_20d:
            print(f"  Volume needed now (20d target): {reading.volume_needed_20d:,} more shares")
        elif reading.volume_needed_5d:
            print(f"  Volume needed now (5d target):  {reading.volume_needed_5d:,} more shares")
        if reading.volume_needed_custom:
            print(
                f"  Volume needed now ({reading.custom_period_days}d target): "
                f"{reading.volume_needed_custom:,} more shares"
            )
        print()

    @staticmethod
    def _print_quotes_table(quotes: list[QuoteData]) -> None:
        has_extended = any(q.extend_hour_price is not None for q in quotes)
        has_overnight = any(q.overnight_price is not None for q in quotes)

        header = f"\n{'Symbol':<8} {'Price':>12} {'Bid':>12} {'Ask':>12} {'Volume':>14}"
        if has_extended:
            header += f" {'ExtHrPrice':>12}"
        if has_overnight:
            header += f" {'OvnPrice':>12}"
        print(header)
        print("-" * len(header.strip()))

        for q in quotes:
            row = (
                f"{q.symbol:<8} {q.price:>12.2f} {q.bid:>12.2f} "
                f"{q.ask:>12.2f} {q.volume:>14,}"
            )
            if has_extended:
                row += f" {q.extend_hour_price:>12.2f}" if q.extend_hour_price is not None else f" {'NA':>12}"
            if has_overnight:
                row += f" {q.overnight_price:>12.2f}" if q.overnight_price is not None else f" {'NA':>12}"
            print(row)
        print()

    @staticmethod
    def _print_quotes_csv(quotes: list[QuoteData]) -> None:
        writer = csv.writer(sys.stdout)
        writer.writerow(list(quotes[0].model_dump().keys()))
        for q in quotes:
            writer.writerow(list(q.model_dump().values()))

    @staticmethod
    def _print_bars_table(
        symbol: str, timeframe: TimeframeEnum, candles: list[CandleData]
    ) -> None:
        print(f"\n{symbol} ({timeframe.value}) - {len(candles)} bars")
        print(f"{'Time':<20} {'Open':>10} {'High':>10} {'Low':>10} {'Close':>10} {'Volume':>12}")
        print("-" * 76)
        for c in candles:
            ts = c.timestamp.strftime("%Y-%m-%d %H:%M")
            print(
                f"{ts:<20} {c.open:>10.2f} {c.high:>10.2f} "
                f"{c.low:>10.2f} {c.close:>10.2f} {c.volume:>12,}"
            )
        print()

    @staticmethod
    def _print_bars_csv(candles: list[CandleData]) -> None:
        writer = csv.writer(sys.stdout)
        writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
        for c in candles:
            writer.writerow(
                [c.timestamp.isoformat(), c.open, c.high, c.low, c.close, c.volume]
            )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="webull",
        description="Agnostic Webull market data CLI (read-only).",
    )
    parser.add_argument("--app-key", help="Webull App Key (overrides env/.env)")
    parser.add_argument("--app-secret", help="Webull App Secret (overrides env/.env)")
    parser.add_argument("--region", choices=["eu", "us"], help="API region")
    parser.add_argument(
        "--format",
        choices=["json", "table", "csv"],
        default="json",
        help="Output format (default: json)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Show verbose SDK/token logging (hidden by default)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    quote_parser = subparsers.add_parser("quote", help="Fetch current snapshot quote(s)")
    quote_parser.add_argument("symbols", nargs="+", help="One or more ticker symbols")
    quote_parser.add_argument(
        "--extended-hours",
        action="store_true",
        help="Include pre-market / after-hours data",
    )
    quote_parser.add_argument(
        "--overnight",
        action="store_true",
        help="Include overnight session data",
    )

    bars_parser = subparsers.add_parser("bars", help="Fetch historical OHLCV bars")
    bars_parser.add_argument("symbol", help="Ticker symbol")
    bars_parser.add_argument(
        "--timeframe",
        default="M5",
        choices=[t.value for t in TimeframeEnum],
        help="Bar timeframe (default: M5)",
    )
    bars_parser.add_argument("--days", type=int, default=5, help="Lookback window in days")
    bars_parser.add_argument("--limit", type=int, default=20, help="Max number of bars")

    fundamentals_parser = subparsers.add_parser(
        "fundamentals", help="Fetch fundamental valuation metrics"
    )
    fundamentals_parser.add_argument("symbols", nargs="+", help="One or more ticker symbols")

    analyst_parser = subparsers.add_parser(
        "analyst", help="Fetch analyst target price and rating consensus"
    )
    analyst_parser.add_argument("symbols", nargs="+", help="One or more ticker symbols")

    technicals_parser = subparsers.add_parser(
        "technicals", help="Compute technical indicators (SMA/EMA/RSI/MACD)"
    )
    technicals_parser.add_argument("symbol", help="Ticker symbol")
    technicals_parser.add_argument(
        "--timeframe",
        default="D1",
        choices=[t.value for t in TimeframeEnum],
        help="Bar timeframe (default: D1)",
    )
    technicals_parser.add_argument(
        "--days", type=int, default=250, help="Lookback window in days (default: 250)"
    )
    technicals_parser.add_argument(
        "--limit", type=int, default=250, help="Max number of bars (default: 250)"
    )

    gauge_parser = subparsers.add_parser(
        "volume-gauge",
        help=(
            "Speedometer-style gauge: is today's volume pacing fast enough "
            "(vs 5d/20d average, or a custom --period) to sustain a move?"
        ),
    )
    gauge_parser.add_argument("symbol", help="Ticker symbol")
    gauge_parser.add_argument(
        "--days",
        type=int,
        default=20,
        help=(
            "Trading days of D1 bars to fetch for the fixed 5d/20d baselines "
            "(default: 20). Raise this only if you also raise --period beyond 20."
        ),
    )
    gauge_parser.add_argument(
        "--period",
        type=int,
        default=None,
        metavar="DAYS",
        help=(
            "Also compute an extra baseline over a custom/longer lookback window "
            "(e.g. 10, 30, 60, 90 trading days), in addition to the fixed 5d/20d "
            "baselines. Automatically fetches enough bars to cover it."
        ),
    )


    subparsers.add_parser(
        "docs",
        help="Print machine-readable CLI documentation (no credentials required)",
    )

    subparsers.add_parser(
        "accounts", help="List accounts accessible to these credentials (read-only)"
    )

    balance_parser = subparsers.add_parser(
        "balance", help="Fetch account balance/equity snapshot (read-only)"
    )
    balance_parser.add_argument("account_id", help="Account ID (see 'webull accounts')")

    positions_parser = subparsers.add_parser(
        "positions", help="List open positions for an account (read-only)"
    )
    positions_parser.add_argument("account_id", help="Account ID (see 'webull accounts')")

    orders_parser = subparsers.add_parser(
        "orders", help="List orders for an account (read-only, no place/cancel/modify)"
    )
    orders_parser.add_argument("account_id", help="Account ID (see 'webull accounts')")
    orders_parser.add_argument(
        "--status",
        choices=["open", "history"],
        default="open",
        help="'open' = pending orders (default), 'history' = past orders (last 7 days by default)",
    )
    orders_parser.add_argument("--page-size", type=int, default=None, help="Records per page (10-100)")
    orders_parser.add_argument(
        "--start-date", default=None, help="History only: yyyy-MM-dd (default: last 7 days, max 6 months back). Official API param."
    )
    orders_parser.add_argument(
        "--end-date",
        default=None,
        help=(
            "History only: yyyy-MM-dd. NOT an official Webull API parameter — filtered "
            "client-side after the fact, since the server ignores it."
        ),
    )
    orders_parser.add_argument(
        "--last-client-order-id",
        default=None,
        help=(
            "History only: cursor from a previous response's client_order_id (official API "
            "param). Only useful for orders placed with a custom client order id; otherwise "
            "the value is the sentinel 'NONE_CLIENT_ORDER_ID' and pagination has no effect."
        ),
    )

    return parser


def _docs_payload() -> dict:
    """
    Build the machine-readable CLI reference used by both `webull docs`
    and the docs/AGENT_CLI_SKILL.md skill file. Keep this in sync with
    _build_parser() whenever a command or flag changes.
    """
    return {
        "name": "webull",
        "description": "Agnostic, read-only Webull market data CLI.",
        "global_options": {
            "--app-key": "Webull App Key (overrides env/.env)",
            "--app-secret": "Webull App Secret (overrides env/.env)",
            "--region": "API region: eu | us",
            "--format": "Output format: json (default) | table | csv",
            "-v/--verbose": "Show verbose SDK/token logging (hidden by default)",
        },
        "json_envelope": {
            "description": (
                "All commands emit this shape in --format json (the default). "
                "Only this JSON is written to stdout; warnings go to stderr."
            ),
            "shape": {
                "status": "ok | partial | error",
                "command": "quote | bars | fundamentals | technicals",
                "data": "<payload or null>",
                "errors": ["list of human-readable warning/error strings"],
            },
        },
        "commands": {
            "quote": {
                "usage": "webull quote SYMBOL [SYMBOL ...] [--extended-hours] [--overnight]",
                "description": "Current snapshot quote(s): price, bid/ask, volume, OHLC.",
                "args": {"symbols": "One or more ticker symbols"},
                "options": {
                    "--extended-hours": "Include pre-market / after-hours fields",
                    "--overnight": "Include overnight session fields (requires separate subscription)",
                },
            },
            "bars": {
                "usage": "webull bars SYMBOL [--timeframe M1|M5|M15|M30|H1|H4|D1|W1|MN] [--days N] [--limit N]",
                "description": "Historical OHLCV bars, ascending by timestamp.",
                "args": {"symbol": "Ticker symbol"},
                "options": {
                    "--timeframe": "Bar timeframe (default: M5)",
                    "--days": "Lookback window in days (default: 5)",
                    "--limit": "Max number of bars (default: 20)",
                },
            },
            "fundamentals": {
                "usage": "webull fundamentals SYMBOL [SYMBOL ...]",
                "description": "Valuation metrics: P/E, P/B, P/S, market cap, EPS, 52w high/low, etc.",
                "args": {"symbols": "One or more ticker symbols"},
                "options": {},
            },
            "analyst": {
                "usage": "webull analyst SYMBOL [SYMBOL ...]",
                "description": (
                    "Analyst target price (mean/low/high/median) and rating consensus "
                    "(strong buy/buy/hold/sell/underperform counts, total analyst count)."
                ),
                "args": {"symbols": "One or more ticker symbols"},
                "options": {},
            },
            "technicals": {
                "usage": "webull technicals SYMBOL [--timeframe ...] [--days N] [--limit N]",
                "description": "Computed indicators: SMA 20/50/200, EMA 12/26, RSI 14, MACD.",
                "args": {"symbol": "Ticker symbol"},
                "options": {
                    "--timeframe": "Bar timeframe (default: D1)",
                    "--days": "Lookback window in days (default: 250)",
                    "--limit": "Max number of bars (default: 250)",
                },
            },
            "volume-gauge": {
                "usage": "webull volume-gauge SYMBOL [--days N] [--period N]",
                "description": (
                    "Speedometer-style gauge: is today's volume pacing fast enough "
                    "(vs the fixed 5-day/20-day average daily volume) to sustain a move? "
                    "Optionally also compares against a custom/longer lookback window via "
                    "--period. One-shot version uses an HTTP snapshot for current volume; "
                    "for a continuously updating gauge fed by live MQTT ticks use "
                    "WebullStreamingClient.track_volume_gauge() in Python instead of the CLI."
                ),
                "args": {"symbol": "Ticker symbol"},
                "options": {
                    "--days": "Bars to fetch for the fixed 5d/20d baselines (default: 20)",
                    "--period": (
                        "Extra custom baseline lookback window in trading days "
                        "(e.g. 10, 30, 60, 90), computed alongside the fixed 5d/20d baselines"
                    ),
                },
            },

            "docs": {
                "usage": "webull docs",
                "description": "Print this machine-readable reference. No credentials required.",
                "args": {},
                "options": {},
            },
            "accounts": {
                "usage": "webull accounts",
                "description": "List accounts accessible to these credentials. Read-only.",
                "args": {},
                "options": {},
            },
            "balance": {
                "usage": "webull balance ACCOUNT_ID",
                "description": "Account balance/equity snapshot: net liquidation, cash, market value, buying power, P/L. Read-only.",
                "args": {"account_id": "Account ID from 'webull accounts'"},
                "options": {},
            },
            "positions": {
                "usage": "webull positions ACCOUNT_ID",
                "description": "Open positions for an account: quantity, cost price, last price, market value, unrealized P/L. Read-only.",
                "args": {"account_id": "Account ID from 'webull accounts'"},
                "options": {},
            },
            "orders": {
                "usage": "webull orders ACCOUNT_ID [--status open|history] [--page-size N] [--start-date yyyy-MM-dd] [--end-date yyyy-MM-dd] [--last-client-order-id ID]",
                "description": "Query orders for an account. Read-only — no order placement, cancellation, or modification is exposed. 'open' lists pending orders; 'history' lists past orders (last 7 days by default, up to 6 months back with --start-date). Webull API rate limit: 40 requests/2 seconds.",
                "args": {"account_id": "Account ID from 'webull accounts'"},
                "options": {
                    "--status": "'open' (default) or 'history'",
                    "--page-size": "Records per page, 10-100 (API default: 10)",
                    "--start-date": "History only: yyyy-MM-dd (default: last 7 days). Official API param.",
                    "--end-date": "History only: yyyy-MM-dd. NOT an official API param — filtered client-side only, since the server ignores it.",
                    "--last-client-order-id": "History only: pagination cursor (official API param), only useful for orders placed with a custom client order id.",
                },
            },
        },
        "credentials": {
            "resolution_order": [
                "--app-key/--app-secret CLI flags",
                "WEBULL_APP_KEY/WEBULL_APP_SECRET env vars",
                ".env file in cwd",
            ],
            "required_for": ["quote", "bars", "fundamentals", "analyst", "technicals", "accounts", "balance", "positions", "orders"],
            "not_required_for": ["docs"],
        },
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "docs":
        print(json.dumps(_docs_payload(), indent=2))
        return 0

    creds = WebullCredentials()
    app_key, app_secret, region = creds.resolve(args.app_key, args.app_secret, args.region)

    if not args.verbose:
        _silence_sdk_logging()

    client = WebullHistoricalClient(app_key, app_secret, region=region)
    cli = WebullCLI(client, output_format=args.format)

    if args.command == "quote":
        return asyncio.run(
            cli.quote(args.symbols, args.extended_hours, args.overnight)
        )

    if args.command == "bars":
        timeframe = TimeframeEnum(args.timeframe)
        return asyncio.run(
            cli.bars(args.symbol, timeframe, args.days, args.limit)
        )

    if args.command == "fundamentals":
        return asyncio.run(cli.fundamentals(args.symbols))

    if args.command == "analyst":
        return asyncio.run(cli.analyst(args.symbols))

    if args.command == "technicals":
        timeframe = TimeframeEnum(args.timeframe)
        return asyncio.run(
            cli.technicals(args.symbol, timeframe, args.days, args.limit)
        )

    if args.command == "volume-gauge":
        return asyncio.run(cli.volume_gauge(args.symbol, args.days, args.period))

    if args.command in ("accounts", "balance", "positions", "orders"):
        account_client = WebullAccountClient(app_key, app_secret, region=region)
        if args.command == "accounts":
            return asyncio.run(cli.accounts(account_client))
        if args.command == "balance":
            return asyncio.run(cli.balance(account_client, args.account_id))
        if args.command == "positions":
            return asyncio.run(cli.positions(account_client, args.account_id))
        return asyncio.run(
            cli.orders(
                account_client,
                args.account_id,
                args.status,
                args.page_size,
                args.start_date,
                args.end_date,
                args.last_client_order_id,
            )
        )

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
