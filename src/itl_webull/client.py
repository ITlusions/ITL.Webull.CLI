"""
Webull Market Data API Client

Provides HTTP-based historical data and MQTT-based real-time streaming.
"""

import asyncio
import logging
from datetime import datetime
from typing import Callable, Optional

# Webull SDK imports
try:
    from webull.core.client import ApiClient
    from webull.data.common.category import Category
    from webull.data.common.subscribe_type import SubscribeType
    from webull.data.data_client import DataClient
    from webull.data.data_streaming_client import DataStreamingClient
    from webull.trade.trade_client import TradeClient
except ImportError:
    raise ImportError(
        "Webull SDK not installed. Install with: "
        "pip install webull-openapi-python-sdk"
    )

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
    TickData,
    VolumeGaugeReading,
)
from .technicals import TechnicalAnalysis
from .volume_gauge import VolumeGaugeCalculator

logger = logging.getLogger(__name__)

# Maps TimeframeEnum values to the Webull API's supported timespan codes:
# [M1, M5, M15, M30, M60, M120, M240, D, W, M, Y]
_TIMESPAN_MAP: dict[str, str] = {
    "M1": "M1",
    "M5": "M5",
    "M15": "M15",
    "M30": "M30",
    "H1": "M60",
    "H4": "M240",
    "D1": "D",
    "W1": "W",
    "MN": "M",
}


class WebullHistoricalClient:
    """
    HTTP-based client for historical market data and snapshots.
    
    Usage:
        client = WebullHistoricalClient(app_key, app_secret, region="eu")
        bars = await client.get_bars("AAPL", "M1", days=5)
        quote = await client.get_snapshot("AAPL")
    """
    
    def __init__(
        self,
        app_key: str,
        app_secret: str,
        region: str = "eu",
        api_endpoint: Optional[str] = None,
    ):
        """
        Initialize Webull historical data client.
        
        Args:
            app_key: Webull App Key
            app_secret: Webull App Secret
            region: "eu" or "us" (default: "eu")
            api_endpoint: Custom API endpoint (optional, auto-detected by region)
        """
        self.app_key = app_key
        self.app_secret = app_secret
        self.region = region
        
        self.api_client = ApiClient(app_key, app_secret, region)
        
        if api_endpoint:
            self.api_client.add_endpoint(region, api_endpoint)
        
        self.data_client = DataClient(self.api_client)
        logger.info(f"WebullHistoricalClient initialized (region={region})")
    
    async def get_bars(
        self,
        symbol: str,
        timeframe: TimeframeEnum | str,
        days: int = 5,
        limit: int = 1000,
    ) -> list[CandleData]:
        """
        Fetch historical OHLCV bars.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL")
            timeframe: TimeframeEnum or string like "M1", "H1", "D1"
            days: Number of days to fetch (max depends on timeframe)
            limit: Max bars to return (API default: 1000)
        
        Returns:
            List of CandleData objects, sorted ascending by timestamp
        """
        if isinstance(timeframe, str):
            timeframe = TimeframeEnum(timeframe)
        
        try:
            # Call Webull API
            res = self.data_client.market_data.get_history_bar(
                symbol,
                Category.US_STOCK.name,
                _TIMESPAN_MAP.get(timeframe.value, timeframe.value),
                limit,
            )
            
            if res.status_code != 200:
                logger.error(
                    f"Failed to fetch bars for {symbol}: "
                    f"{res.status_code} {res.text}"
                )
                return []
            
            data = res.json()
            
            # Handle both response formats: list or dict with "data" key
            if isinstance(data, list):
                bar_data = data
            elif isinstance(data, dict) and "data" in data:
                bar_data = data["data"]
            else:
                logger.warning(f"Unexpected response format for {symbol}: {type(data)}")
                return []
            
            if not bar_data:
                logger.warning(f"No bar data returned for {symbol}")
                return []
            
            bars = []
            for bar in bar_data:
                try:
                    candle = CandleData(
                        symbol=symbol,
                        timestamp=datetime.strptime(
                            bar["time"], "%Y-%m-%dT%H:%M:%S.%f%z"
                        ).replace(tzinfo=None),
                        timeframe=timeframe,
                        open=float(bar["open"]),
                        high=float(bar["high"]),
                        low=float(bar["low"]),
                        close=float(bar["close"]),
                        volume=int(float(bar.get("volume", 0))),
                        vwap=float(bar["vwap"]) if "vwap" in bar else None,
                        count=int(bar["n"]) if "n" in bar else None,
                    )
                    bars.append(candle)
                except (ValueError, KeyError) as e:
                    logger.warning(f"Skipped malformed bar for {symbol}: {e}")
            
            logger.info(f"Fetched {len(bars)} bars for {symbol} ({timeframe.value})")
            return sorted(bars, key=lambda b: b.timestamp)
        
        except Exception as e:
            logger.error(f"Error fetching bars: {e}")
            return []
    
    async def get_snapshot(
        self,
        symbol: str,
        extend_hours: bool = False,
        overnight: bool = False,
    ) -> Optional[QuoteData]:
        """
        Fetch latest snapshot (current quote) for a symbol.
        
        Args:
            symbol: Stock symbol
            extend_hours: Include pre-market / after-hours data
            overnight: Include overnight session data
        
        Returns:
            QuoteData object or None if failed
        """
        try:
            res = self.data_client.market_data.get_snapshot(
                symbol,
                Category.US_STOCK.name,
                extend_hour_required=extend_hours,
                overnight_required=overnight,
            )
            
            if res.status_code != 200:
                logger.error(
                    f"Failed to fetch snapshot for {symbol}: "
                    f"{res.status_code} {res.text}"
                )
                return None
            
            data = res.json()
            
            # Handle both response formats: list or dict with "data" key
            if isinstance(data, list):
                snapshots = data
            elif isinstance(data, dict) and "data" in data:
                snapshots = data["data"]
            else:
                logger.warning(f"Unexpected response format for {symbol}: {type(data)}")
                return None
            
            if not snapshots:
                logger.warning(f"No snapshot data for {symbol}")
                return None
            
            snap = snapshots[0]
            logger.debug(f"Snapshot data for {symbol}: {snap}")
            
            price = float(snap["price"])

            def _f(key: str) -> Optional[float]:
                val = snap.get(key)
                return float(val) if val is not None else None

            def _i(key: str) -> Optional[int]:
                val = snap.get(key)
                return int(float(val)) if val is not None else None

            def _ts(key: str) -> Optional[datetime]:
                val = snap.get(key)
                return datetime.fromtimestamp(int(val) / 1000) if val is not None else None

            quote = QuoteData(
                symbol=symbol,
                timestamp=datetime.fromtimestamp(int(snap["quote_time"]) / 1000),
                price=price,
                bid=float(snap.get("bid", price)),
                ask=float(snap.get("ask", price)),
                bid_size=int(float(snap.get("bid_size", 0))),
                ask_size=int(float(snap.get("ask_size", 0))),
                volume=int(float(snap.get("volume", 0))),
                last_volume=0,
                high=float(snap.get("high", price)),
                low=float(snap.get("low", price)),
                open=float(snap.get("open", price)),
                preClose=float(snap.get("pre_close", price)),
                extend_hour_price=_f("extend_hour_last_price"),
                extend_hour_high=_f("extend_hour_high"),
                extend_hour_low=_f("extend_hour_low"),
                extend_hour_change=_f("extend_hour_change"),
                extend_hour_change_ratio=_f("extend_hour_change_ratio"),
                extend_hour_volume=_i("extend_hour_volume"),
                extend_hour_timestamp=_ts("extend_hour_last_trade_time"),
                overnight_price=_f("ovn_price"),
                overnight_high=_f("ovn_high"),
                overnight_low=_f("ovn_low"),
                overnight_change=_f("ovn_change"),
                overnight_change_ratio=_f("ovn_change_ratio"),
                overnight_volume=_i("ovn_volume"),
                overnight_bid=_f("ovn_bid"),
                overnight_ask=_f("ovn_ask"),
                overnight_timestamp=_ts("ovn_last_trade_time"),
            )
            logger.info(f"Fetched snapshot for {symbol}: ${quote.price}")
            return quote
        
        except Exception as e:
            logger.error(f"Error fetching snapshot: {e}")
            return None
    
    async def get_fundamentals(self, symbol: str) -> Optional[FundamentalsData]:
        """
        Fetch fundamental valuation metrics for a symbol.

        Fundamentals are returned as part of the snapshot payload, so this
        issues the same snapshot request and extracts the valuation fields.

        Args:
            symbol: Stock symbol

        Returns:
            FundamentalsData object or None if failed
        """
        try:
            res = self.data_client.market_data.get_snapshot(
                symbol,
                Category.US_STOCK.name,
            )

            if res.status_code != 200:
                logger.error(
                    f"Failed to fetch fundamentals for {symbol}: "
                    f"{res.status_code} {res.text}"
                )
                return None

            data = res.json()
            if isinstance(data, list):
                snapshots = data
            elif isinstance(data, dict) and "data" in data:
                snapshots = data["data"]
            else:
                logger.warning(f"Unexpected response format for {symbol}: {type(data)}")
                return None

            if not snapshots:
                logger.warning(f"No fundamentals data for {symbol}")
                return None

            snap = snapshots[0]

            def _f(key: str) -> Optional[float]:
                val = snap.get(key)
                return float(val) if val is not None else None

            def _i(key: str) -> Optional[int]:
                val = snap.get(key)
                return int(float(val)) if val is not None else None

            fundamentals = FundamentalsData(
                symbol=symbol,
                pe_ratio=_f("pe_ratio"),
                pb_ratio=_f("pb_ratio"),
                ps_ratio=_f("ps_ratio"),
                market_value=_f("market_value"),
                neg_market_value=_f("neg_market_value"),
                dividend_yield=_f("yield"),
                total_shares=_i("total_shares"),
                outstanding_shares=_i("out_standing_shares"),
                week52_high=_f("fifty_two_wk_high"),
                week52_low=_f("fifty_two_wk_low"),
                turnover=_f("turnover"),
                eps=_f("eps"),
                eps_ttm=_f("eps_ttm"),
                bps=_f("bps"),
            )
            logger.info(f"Fetched fundamentals for {symbol}")
            return fundamentals

        except Exception as e:
            logger.error(f"Error fetching fundamentals: {e}")
            return None

    async def get_analyst_data(self, symbol: str) -> Optional[AnalystData]:
        """
        Fetch analyst target price and rating consensus for a symbol.

        Combines two separate Webull endpoints (analyst target price,
        analyst rating) into a single result.

        Args:
            symbol: Stock symbol

        Returns:
            AnalystData object or None if both calls failed
        """
        def _f(val) -> Optional[float]:
            return float(val) if val is not None else None

        def _i(val) -> Optional[int]:
            return int(float(val)) if val is not None else None

        def _ts(val) -> Optional[datetime]:
            if not val:
                return None
            try:
                return datetime.fromisoformat(str(val).replace("Z", "+00:00"))
            except ValueError:
                return None

        target_price: dict = {}
        rating: dict = {}
        got_any = False

        try:
            res = self.data_client.instrument.get_analyst_target_price(
                symbol, Category.US_STOCK.name
            )
            if res.status_code == 200:
                target_price = res.json() or {}
                got_any = True
            else:
                logger.warning(
                    f"Failed to fetch analyst target price for {symbol}: "
                    f"{res.status_code} {res.text}"
                )
        except Exception as e:
            logger.error(f"Error fetching analyst target price: {e}")

        try:
            res = self.data_client.instrument.get_analyst_rating(
                symbol, Category.US_STOCK.name
            )
            if res.status_code == 200:
                rating = res.json() or {}
                got_any = True
            else:
                logger.warning(
                    f"Failed to fetch analyst rating for {symbol}: "
                    f"{res.status_code} {res.text}"
                )
        except Exception as e:
            logger.error(f"Error fetching analyst rating: {e}")

        if not got_any:
            return None

        analyst = AnalystData(
            symbol=symbol,
            currency=target_price.get("currency"),
            effective_start_date=_ts(
                target_price.get("effective_start_date")
                or rating.get("effective_start_date")
            ),
            target_price_mean=_f(target_price.get("mean")),
            target_price_low=_f(target_price.get("low")),
            target_price_high=_f(target_price.get("high")),
            target_price_median=_f(target_price.get("median")),
            analyst_count=_i(rating.get("number")),
            rating_strong_buy=_i(rating.get("strong_buy")),
            rating_buy=_i(rating.get("buy")),
            rating_hold=_i(rating.get("hold")),
            rating_sell=_i(rating.get("sell")),
            rating_under_perform=_i(rating.get("under_perform")),
        )
        logger.info(f"Fetched analyst data for {symbol}")
        return analyst

    async def get_batch_snapshots(
        self,
        symbols: list[str],
        extend_hours: bool = False,
        overnight: bool = False,
    ) -> dict[str, Optional[QuoteData]]:
        """
        Fetch snapshots for multiple symbols efficiently.
        
        Args:
            symbols: List of stock symbols
            extend_hours: Include pre-market / after-hours data
            overnight: Include overnight session data
        
        Returns:
            Dict mapping symbol -> QuoteData (or None if failed)
        """
        results = {}
        for symbol in symbols:
            results[symbol] = await self.get_snapshot(symbol, extend_hours, overnight)
        return results


class WebullAccountClient:
    """
    Read-only client for account identity, balance, and position data.

    Intentionally exposes no order placement, cancellation, or modification
    methods — only GET-style lookups via the Webull trading API's
    account/list, assets/balance, and assets/positions endpoints.

    Usage:
        client = WebullAccountClient(app_key, app_secret, region="eu")
        accounts = await client.get_accounts()
        balance = await client.get_balance(accounts[0].account_id)
        positions = await client.get_positions(accounts[0].account_id)
    """

    def __init__(
        self,
        app_key: str,
        app_secret: str,
        region: str = "eu",
        api_endpoint: Optional[str] = None,
    ):
        """
        Initialize Webull account/trade client (read-only usage).

        Args:
            app_key: Webull App Key
            app_secret: Webull App Secret
            region: "eu" or "us" (default: "eu")
            api_endpoint: Custom API endpoint (optional, auto-detected by region)
        """
        self.app_key = app_key
        self.app_secret = app_secret
        self.region = region

        self.api_client = ApiClient(app_key, app_secret, region)

        if api_endpoint:
            self.api_client.add_endpoint(region, api_endpoint)

        self.trade_client = TradeClient(self.api_client)
        logger.info(f"WebullAccountClient initialized (region={region})")

    @staticmethod
    def _first(d: dict, *keys: str) -> Optional[object]:
        for key in keys:
            if key in d and d[key] is not None:
                return d[key]
        return None

    @staticmethod
    def _rows(data) -> list[dict]:
        """Normalize a Webull response body into a list of row dicts."""
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("data", "items", "positions", "accounts", "list"):
                if isinstance(data.get(key), list):
                    return data[key]
            return [data]
        return []

    async def get_accounts(self) -> list[AccountSummary]:
        """
        List accounts accessible to these credentials.

        Returns:
            List of AccountSummary objects (empty list on failure).
        """
        try:
            res = self.trade_client.account_v2.get_account_list()
            if res.status_code != 200:
                logger.error(f"Failed to fetch account list: {res.status_code} {res.text}")
                return []

            rows = self._rows(res.json())
            accounts = []
            for row in rows:
                account_id = self._first(row, "account_id", "accountId", "id")
                if account_id is None:
                    continue
                accounts.append(
                    AccountSummary(
                        account_id=str(account_id),
                        account_type=self._first(row, "account_type", "accountType"),
                        currency=self._first(row, "currency", "account_currency"),
                        status=self._first(row, "status", "account_status"),
                        raw=row,
                    )
                )
            logger.info(f"Fetched {len(accounts)} account(s)")
            return accounts
        except Exception as e:
            logger.error(f"Error fetching account list: {e}")
            return []

    async def get_balance(
        self, account_id: str, currency: str = "USD"
    ) -> Optional[AccountBalance]:
        """
        Fetch account balance/equity snapshot.

        Args:
            account_id: Account ID (from get_accounts())
            currency: Currency for totals (default: "USD")

        Returns:
            AccountBalance object or None if failed.
        """
        try:
            res = self.trade_client.account_v2.get_account_balance(account_id)
            if res.status_code != 200:
                logger.error(
                    f"Failed to fetch balance for {account_id}: {res.status_code} {res.text}"
                )
                return None

            rows = self._rows(res.json())
            if not rows:
                logger.warning(f"No balance data for {account_id}")
                return None
            row = rows[0]

            def _f(*keys: str) -> Optional[float]:
                val = self._first(row, *keys)
                return float(val) if val is not None else None

            # Per-currency breakdown (buying_power/net-liquidation aren't top-level).
            currency_assets = row.get("account_currency_assets") or []
            resolved_currency = self._first(row, "total_asset_currency", "currency") or currency
            match = next(
                (a for a in currency_assets if a.get("currency") == resolved_currency),
                None,
            )
            buying_power = None
            if match is not None and match.get("buying_power") is not None:
                buying_power = float(match["buying_power"])
            elif currency_assets:
                try:
                    buying_power = sum(float(a.get("buying_power", 0)) for a in currency_assets)
                except (TypeError, ValueError):
                    buying_power = None

            total_market_value = _f("total_market_value")
            total_cash = _f("total_cash_balance", "total_cash")
            net_liquidation = (
                total_market_value + total_cash
                if total_market_value is not None and total_cash is not None
                else None
            )

            balance = AccountBalance(
                account_id=str(account_id),
                currency=resolved_currency,
                net_liquidation=net_liquidation,
                total_cash=total_cash,
                total_market_value=total_market_value,
                buying_power=buying_power,
                unrealized_pnl=_f("total_unrealized_profit_loss", "unrealized_pnl"),
                realized_pnl=_f("total_realized_profit_loss", "realized_pnl"),
                raw=row,
            )
            logger.info(f"Fetched balance for account {account_id}")
            return balance
        except Exception as e:
            logger.error(f"Error fetching balance: {e}")
            return None

    async def get_positions(self, account_id: str) -> list[Position]:
        """
        Fetch open positions for an account.

        Args:
            account_id: Account ID (from get_accounts())

        Returns:
            List of Position objects (empty list if none or on failure).
        """
        try:
            res = self.trade_client.account_v2.get_account_position(account_id)
            if res.status_code != 200:
                logger.error(
                    f"Failed to fetch positions for {account_id}: {res.status_code} {res.text}"
                )
                return []

            rows = self._rows(res.json())

            def _f(row: dict, *keys: str) -> Optional[float]:
                val = self._first(row, *keys)
                return float(val) if val is not None else None

            positions = []
            for row in rows:
                symbol = self._first(row, "symbol", "ticker", "stock_symbol")
                if symbol is None:
                    continue
                positions.append(
                    Position(
                        account_id=str(account_id),
                        symbol=str(symbol),
                        instrument_id=self._first(row, "instrument_id", "instrumentId", "position_id"),
                        quantity=_f(row, "quantity", "qty", "position"),
                        cost_price=_f(row, "cost_price", "costPrice", "avg_cost"),
                        last_price=_f(row, "last_price", "lastPrice", "market_price"),
                        market_value=_f(row, "market_value", "marketValue"),
                        unrealized_pnl=_f(
                            row, "unrealized_profit_loss", "unrealized_pnl", "unrealizedProfitLoss"
                        ),
                        unrealized_pnl_ratio=_f(
                            row, "unrealized_profit_loss_ratio", "unrealized_pnl_ratio", "unrealizedProfitLossRatio"
                        ),
                        currency=self._first(row, "currency"),
                        raw=row,
                    )
                )
            logger.info(f"Fetched {len(positions)} position(s) for account {account_id}")
            return positions
        except Exception as e:
            logger.error(f"Error fetching positions: {e}")
            return []

    def _parse_order_rows(self, account_id: str, data) -> list[Order]:
        """
        Parse a Webull order-query response body (order/history, order/open) into
        Order models.

        The API returns a list of "combo" envelopes, each shaped like:
        {"client_order_id": ..., "combo_type": "NORMAL", "orders": [{...actual order fields...}]}
        The individual order fields live in the nested "orders" list, not on the envelope.
        """
        envelopes = self._rows(data)
        rows: list[dict] = []
        for env in envelopes:
            nested = env.get("orders") if isinstance(env, dict) else None
            if isinstance(nested, list) and nested:
                rows.extend(nested)
            elif isinstance(env, dict):
                rows.append(env)

        def _f(row: dict, *keys: str) -> Optional[float]:
            val = self._first(row, *keys)
            return float(val) if val is not None else None

        def _ts(row: dict, *keys: str) -> Optional[datetime]:
            val = self._first(row, *keys)
            return datetime.fromtimestamp(int(val) / 1000) if val is not None else None

        orders = []
        for row in rows:
            client_order_id = self._first(row, "client_order_id")
            if client_order_id is None:
                continue
            orders.append(
                Order(
                    account_id=str(account_id),
                    client_order_id=str(client_order_id),
                    order_id=self._first(row, "order_id"),
                    symbol=self._first(row, "symbol"),
                    side=self._first(row, "side"),
                    status=self._first(row, "status"),
                    order_type=self._first(row, "order_type"),
                    time_in_force=self._first(row, "time_in_force"),
                    total_quantity=_f(row, "total_quantity"),
                    filled_quantity=_f(row, "filled_quantity"),
                    filled_price=_f(row, "filled_price"),
                    limit_price=_f(row, "limit_price"),
                    stop_price=_f(row, "stop_price"),
                    place_time=_ts(row, "place_time"),
                    filled_time=_ts(row, "filled_time"),
                    raw=row,
                )
            )
        return orders

    async def get_open_orders(
        self, account_id: str, page_size: Optional[int] = None
    ) -> list[Order]:
        """
        Fetch pending (open) orders for an account. Read-only lookup — does not
        modify, cancel, or place any order.

        Args:
            account_id: Account ID (from get_accounts())
            page_size: Records per page, 10-100 (API default: 10)

        Returns:
            List of Order objects (empty list if none or on failure).
        """
        try:
            res = self.trade_client.order_v3.get_order_open(account_id, page_size=page_size)
            if res.status_code != 200:
                logger.error(
                    f"Failed to fetch open orders for {account_id}: {res.status_code} {res.text}"
                )
                return []
            orders = self._parse_order_rows(account_id, res.json())
            logger.info(f"Fetched {len(orders)} open order(s) for account {account_id}")
            return orders
        except Exception as e:
            logger.error(f"Error fetching open orders: {e}")
            return []

    async def get_order_history(
        self,
        account_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        page_size: Optional[int] = None,
        last_client_order_id: Optional[str] = None,
    ) -> list[Order]:
        """
        Fetch historical orders for an account (past 7 days by default, up to
        6 months back with start_date). Read-only lookup.

        Per the official Webull API reference
        (https://developer.webull.eu/apis/docs/reference/order-history), the
        documented request only supports `account_id`, `start_date`,
        `page_size`, and the cursor `last_client_order_id` — there is NO
        `end_date` query parameter in the real API contract. The underlying
        SDK request class exposes a `set_end_date()` method that is NOT part
        of the documented API and is silently ignored server-side (verified
        empirically: two non-overlapping `start_date`/`end_date` windows
        returned overlapping, out-of-range results). Because of this,
        `end_date` here is enforced entirely client-side, after the fact, by
        filtering the page the server returns.

        Cursor-based pagination via `last_client_order_id` only works for
        orders placed with a custom client order id; orders without one all
        share the sentinel value "NONE_CLIENT_ORDER_ID" in both the request
        and response, making the cursor a no-op for those. In practice this
        means: expect at most `page_size` (max 100) usable results per call,
        most-recent-first, and do not rely on this endpoint for a complete
        historical archive beyond that.

        Args:
            account_id: Account ID (from get_accounts())
            start_date: "yyyy-MM-dd" (default: last 7 days; official API param)
            end_date: "yyyy-MM-dd" (NOT part of the official API; enforced
                client-side only, see note above)
            page_size: Records per page, 10-100 (API default: 10)
            last_client_order_id: Cursor from a previous response's envelope
                `client_order_id` (official API param); only useful when that
                value isn't the "NONE_CLIENT_ORDER_ID" sentinel

        Returns:
            List of Order objects (empty list if none or on failure).
        """
        try:
            res = self.trade_client.order_v3.get_order_history(
                account_id,
                page_size=page_size,
                start_date=start_date,
                last_client_order_id=last_client_order_id,
            )
            if res.status_code != 200:
                logger.error(
                    f"Failed to fetch order history for {account_id}: {res.status_code} {res.text}"
                )
                return []
            orders = self._parse_order_rows(account_id, res.json())

            if end_date is not None:
                end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(
                    hour=23, minute=59, second=59
                )
                before_filter = len(orders)
                orders = [o for o in orders if o.place_time is None or o.place_time <= end_dt]
                if before_filter != len(orders):
                    logger.warning(
                        f"Client-side filtered end_date={end_date} (not a real Webull API "
                        f"param); dropped {before_filter - len(orders)} order(s) that the "
                        "server returned outside the requested window. Results may still be "
                        "incomplete since there is no working pagination cursor for orders "
                        "without a custom client_order_id."
                    )

            logger.info(f"Fetched {len(orders)} historical order(s) for account {account_id}")
            return orders
        except Exception as e:
            logger.error(f"Error fetching order history: {e}")
            return []


class WebullStreamingClient:
    """
    MQTT-based real-time market data streaming.
    
    Usage:
        client = WebullStreamingClient(app_key, app_secret, region="eu")
        
        def on_quote(topic, quotes):
            for q in quotes:
                print(f"{q.symbol}: ${q.price}")
        
        client.on_quotes_message = on_quote
        client.subscribe(["AAPL", "TSLA"], types=["QUOTE", "SNAPSHOT"])
        client.start_streaming()

    Note:
        subscribe() is safe to call before start_streaming(): the SDK's
        access token is only obtained during connect_and_loop_forever()
        (via an internal _init_client() call), so any subscription request
        made beforehand is queued and automatically sent once the MQTT
        connection succeeds (see _handle_connect below). Calling the
        underlying SDK's subscribe() before that point raises
        ServerException 401 INVALID_TOKEN.
    """
    
    def __init__(
        self,
        app_key: str,
        app_secret: str,
        session_id: str,
        region: str = "eu",
        http_endpoint: Optional[str] = None,
        mqtt_endpoint: Optional[str] = None,
    ):
        """
        Initialize Webull streaming client.
        
        Args:
            app_key: Webull App Key
            app_secret: Webull App Secret
            session_id: Unique session ID (e.g., "nexustrade-session-1")
            region: "eu" or "us"
            http_endpoint: Custom HTTP API endpoint (optional)
            mqtt_endpoint: Custom MQTT endpoint (optional)
        """
        self.app_key = app_key
        self.app_secret = app_secret
        self.session_id = session_id
        self.region = region
        
        self.client = DataStreamingClient(
            app_key,
            app_secret,
            region,
            session_id,
            http_host=http_endpoint,
            mqtt_host=mqtt_endpoint,
        )
        
        # Callback handlers
        self.on_connect_success: Optional[Callable] = None
        self.on_quotes_message: Optional[Callable[[str, list[QuoteData]], None]] = None
        self.on_snapshot_message: Optional[Callable[[str, list[QuoteData]], None]] = None
        self.on_tick_message: Optional[Callable[[str, list[TickData]], None]] = None
        self.on_subscribe_success: Optional[Callable] = None
        self.on_error: Optional[Callable[[str], None]] = None
        self.on_volume_gauge: Optional[Callable[[VolumeGaugeReading], None]] = None
        
        # Pending subscription requests, queued until the MQTT connection
        # is established (the SDK only fetches its access token inside
        # connect_and_loop_forever(), so subscribe() cannot succeed before then).
        self._pending_subscriptions: list[tuple[list[str], list[str]]] = []
        self._connected = False
        
        # symbol -> VolumeGaugeCalculator baseline, for symbols registered via
        # track_volume_gauge(). Every streaming quote/snapshot tick for a
        # tracked symbol recomputes its gauge and fires on_volume_gauge.
        self._volume_gauges: dict[str, VolumeGaugeCalculator] = {}
        
        # Wire up internal callbacks
        self.client.on_connect_success = self._handle_connect
        self.client.on_quotes_message = self._handle_quotes
        self.client.on_snapshot_message = self._handle_snapshot
        self.client.on_tick_message = self._handle_tick
        self.client.on_subscribe_success = self._handle_subscribe
        self.client.on_error = self._handle_error
        
        logger.info(f"WebullStreamingClient initialized (session={session_id})")
    
    def subscribe(
        self,
        symbols: list[str],
        types: Optional[list[str]] = None,
    ) -> None:
        """
        Subscribe to real-time data for symbols.
        
        Args:
            symbols: List of stock symbols
            types: Subscription types: ["QUOTE", "SNAPSHOT", "TICK"]
                   (default: ["QUOTE", "SNAPSHOT"])
        """
        if types is None:
            types = ["QUOTE", "SNAPSHOT"]
        
        subscribe_types = [SubscribeType[t].name for t in types]
        
        if not self._connected:
            # MQTT connection (and its access token) isn't established yet;
            # queue the request and send it once _handle_connect fires.
            self._pending_subscriptions.append((symbols, subscribe_types))
            logger.info(
                f"Queued subscription for {symbols} ({', '.join(types)}) "
                "until MQTT connection is established"
            )
            return
        
        self._send_subscribe(symbols, subscribe_types)
    
    def unsubscribe(self, symbols: list[str]) -> None:
        """Unsubscribe from symbols."""
        self.client.unsubscribe(symbols, Category.US_STOCK.name)
        logger.info(f"Unsubscribed from {symbols}")
    
    def track_volume_gauge(self, symbol: str, daily_bars: list[CandleData]) -> None:
        """
        Register a 5-day/20-day daily-volume baseline for `symbol` so that
        every subsequent streaming quote/snapshot tick recomputes a live
        speedometer-style VolumeGaugeReading and fires on_volume_gauge.
        
        `symbol` must also be subscribed via subscribe() (types=["QUOTE"]
        and/or ["SNAPSHOT"]) to actually receive ticks.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL")
            daily_bars: D1 CandleData bars, ascending by timestamp, e.g.:
                bars = await WebullHistoricalClient(...).get_bars(
                    symbol, TimeframeEnum.D1, days=25, limit=25
                )
                stream.track_volume_gauge(symbol, bars)
        """
        self._volume_gauges[symbol] = VolumeGaugeCalculator(daily_bars)
        logger.info(
            f"Tracking volume gauge for {symbol} ({len(daily_bars)} daily bars baseline)"
        )
    
    def untrack_volume_gauge(self, symbol: str) -> None:
        """Stop computing gauge readings for `symbol`."""
        self._volume_gauges.pop(symbol, None)
    
    def start_streaming(self) -> None:
        """
        Start the MQTT connection loop (blocking).
        This runs forever until stop() is called.
        """
        logger.info("Starting MQTT stream loop...")
        self.client.connect_and_loop_forever()
    
    async def start_streaming_async(self) -> None:
        """
        Start streaming in an asyncio task (non-blocking).
        """
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self.start_streaming)
    
    def stop_streaming(self) -> None:
        """Stop the MQTT connection."""
        self.client.disconnect()
        self._connected = False
        logger.info("MQTT stream stopped")
    
    def _send_subscribe(self, symbols: list[str], subscribe_types: list[str]) -> None:
        """Issue the actual (HTTP) subscribe call to the SDK."""
        self.client.subscribe(
            symbols,
            Category.US_STOCK.name,
            subscribe_types,
        )
        logger.info(f"Subscribed to {symbols} ({', '.join(subscribe_types)})")
    
    # Internal callback handlers
    def _handle_connect(self, client, api_client, session_id):
        logger.info(f"MQTT connected (session={session_id})")
        self._connected = True
        
        # Flush any subscriptions queued before the connection/token was ready.
        pending, self._pending_subscriptions = self._pending_subscriptions, []
        for symbols, subscribe_types in pending:
            try:
                self._send_subscribe(symbols, subscribe_types)
            except Exception as e:
                logger.error(f"Failed to send queued subscription for {symbols}: {e}")
        
        if self.on_connect_success:
            self.on_connect_success(client, api_client, session_id)
    
    def _handle_quotes(self, client, topic, quotes):
        """Parse Webull quote messages into QuoteData objects."""
        try:
            parsed_quotes = self._parse_quotes(quotes)
            self._emit_volume_gauge(parsed_quotes)
            if self.on_quotes_message:
                self.on_quotes_message(topic, parsed_quotes)
        except Exception as e:
            logger.error(f"Error parsing quotes: {e}")
    
    def _handle_snapshot(self, client, topic, snapshots):
        """Parse Webull snapshot messages."""
        try:
            parsed = self._parse_quotes(snapshots)
            self._emit_volume_gauge(parsed)
            if self.on_snapshot_message:
                self.on_snapshot_message(topic, parsed)
        except Exception as e:
            logger.error(f"Error parsing snapshots: {e}")
    
    def _emit_volume_gauge(self, quotes: list[QuoteData]) -> None:
        """Recompute and emit a live VolumeGaugeReading for any tracked symbols."""
        if not self._volume_gauges:
            return
        for q in quotes:
            calculator = self._volume_gauges.get(q.symbol)
            if calculator is None:
                continue
            try:
                reading = calculator.compute(q.symbol, q.volume, now=q.timestamp)
                if self.on_volume_gauge:
                    self.on_volume_gauge(reading)
            except Exception as e:
                logger.error(f"Error computing volume gauge for {q.symbol}: {e}")
    
    def _handle_tick(self, client, topic, ticks):
        """Parse Webull tick messages into TickData objects."""
        try:
            parsed_ticks = []
            for tick in ticks:
                parsed_ticks.append(
                    TickData(
                        symbol=tick.get("symbol", "UNKNOWN"),
                        timestamp=datetime.fromtimestamp(tick.get("t", 0) / 1000),
                        price=float(tick.get("p", 0)),
                        size=int(tick.get("s", 0)),
                        side=tick.get("side", "UNKNOWN"),
                    )
                )
            
            if self.on_tick_message:
                self.on_tick_message(topic, parsed_ticks)
        except Exception as e:
            logger.error(f"Error parsing ticks: {e}")
    
    def _handle_subscribe(self, client, api_client, session_id):
        logger.info(f"Subscription confirmed (session={session_id})")
        if self.on_subscribe_success:
            self.on_subscribe_success(client, api_client, session_id)
    
    def _handle_error(self, message):
        logger.error(f"Webull streaming error: {message}")
        if self.on_error:
            self.on_error(message)
    
    @staticmethod
    def _parse_quotes(quotes_data) -> list[QuoteData]:
        """Convert Webull quote JSON to QuoteData objects."""
        parsed = []
        
        if isinstance(quotes_data, dict):
            quotes_data = [quotes_data]
        
        for q in quotes_data:
            try:
                quote = QuoteData(
                    symbol=q.get("symbol", "UNKNOWN"),
                    timestamp=datetime.fromtimestamp(q.get("t", 0) / 1000),
                    price=float(q.get("p", 0)),
                    bid=float(q.get("bp", q.get("p", 0))),
                    ask=float(q.get("ap", q.get("p", 0))),
                    bid_size=int(q.get("bv", 0)),
                    ask_size=int(q.get("av", 0)),
                    volume=int(q.get("v", 0)),
                    last_volume=int(q.get("lv", 0)),
                    high=float(q.get("h", 0)),
                    low=float(q.get("l", 0)),
                    open=float(q.get("o", 0)),
                    preClose=float(q.get("pc", 0)),
                )
                parsed.append(quote)
            except (ValueError, KeyError) as e:
                logger.warning(f"Skipped malformed quote: {e}")
        
        return parsed


class WebullMarketFeed:
    """
    Unified market data feed combining historical and streaming.
    
    Usage:
        feed = WebullMarketFeed(app_key, app_secret)
        data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5, days=5)
    """
    
    def __init__(
        self,
        app_key: str,
        app_secret: str,
        region: str = "eu",
    ):
        self.app_key = app_key
        self.app_secret = app_secret
        self.region = region
        
        self.historical = WebullHistoricalClient(app_key, app_secret, region)
        self.streaming: Optional[WebullStreamingClient] = None
        
        self._snapshots_cache: dict[str, QuoteData] = {}
    
    async def get_analysis_data(
        self,
        symbol: str,
        timeframe: TimeframeEnum = TimeframeEnum.M5,
        days: int = 5,
    ) -> dict:
        """
        Fetch complete analysis dataset for a symbol.
        
        Returns dict with:
            - bars: List[CandleData]
            - current_snapshot: QuoteData
            - summary: dict with OHLC, volume, moving averages
        """
        bars = await self.historical.get_bars(symbol, timeframe, days)
        snapshot = await self.historical.get_snapshot(symbol)
        
        if not bars or not snapshot:
            return {"error": f"No data available for {symbol}"}
        
        # Full technical indicators (SMA/EMA/RSI/MACD)
        technicals = TechnicalAnalysis(bars).compute(symbol, timeframe)

        # Fundamentals (best-effort; not fatal if unavailable)
        fundamentals = await self.historical.get_fundamentals(symbol)

        closes = [b.close for b in bars]
        volumes = [b.volume for b in bars]
        
        return {
            "symbol": symbol,
            "timeframe": timeframe.value,
            "bars": [b.dict() for b in bars],
            "current_snapshot": snapshot.dict(),
            "fundamentals": fundamentals.dict() if fundamentals else None,
            "technicals": technicals.dict(),
            "summary": {
                "last_close": bars[-1].close,
                "current_price": snapshot.price,
                "high_52w": max(b.high for b in bars),
                "low_52w": min(b.low for b in bars),
                "avg_volume": sum(volumes) / len(volumes) if volumes else 0,
                "sma_20": technicals.sma_20,
                "sma_50": technicals.sma_50,
                "bid_ask_spread": snapshot.ask - snapshot.bid,
                "spread_pct": ((snapshot.ask - snapshot.bid) / snapshot.price * 100)
                    if snapshot.price > 0 else 0,
            },
        }
    
    async def multi_symbol_analysis(
        self,
        symbols: list[str],
        timeframe: TimeframeEnum = TimeframeEnum.M5,
    ) -> list[dict]:
        """Fetch analysis for multiple symbols."""
        tasks = [
            self.get_analysis_data(sym, timeframe)
            for sym in symbols
        ]
        return await asyncio.gather(*tasks)
    
    async def get_volume_gauge(
        self,
        symbol: str,
        lookback_days: int = 20,
    ) -> Optional[VolumeGaugeReading]:
        """
        One-shot "speedometer" volume-pace gauge: is today's volume pacing
        fast enough (vs. the `lookback_days` 5-day/20-day average daily
        volume) to sustain a move?
        
        Uses a single HTTP snapshot for the current volume. For a
        continuously updating gauge fed by live MQTT ticks, fetch the same
        daily bars and pass them to WebullStreamingClient.track_volume_gauge()
        instead.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL")
            lookback_days: Daily bars to fetch for the 5d/20d baseline (default: 20)
        
        Returns:
            VolumeGaugeReading, or None if bars/snapshot are unavailable.
        """
        daily_bars = await self.historical.get_bars(
            symbol, TimeframeEnum.D1, days=lookback_days, limit=lookback_days
        )
        snapshot = await self.historical.get_snapshot(symbol)
        if not daily_bars or not snapshot:
            return None
        return VolumeGaugeCalculator(daily_bars).compute(symbol, snapshot.volume)
