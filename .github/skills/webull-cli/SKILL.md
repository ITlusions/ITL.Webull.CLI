---
name: webull-cli
description: "Use the `webull` CLI (itl-webull package) to fetch market data and read-only account info: current quotes (with pre-market/after-hours/overnight), historical OHLCV bars, fundamentals (P/E, P/B, EPS, market cap), computed technical indicators (SMA/EMA/RSI/MACD), account list, account balance, open positions, and order queries (open/history). USE FOR: fetching stock quotes, historical bars, fundamentals, technical indicators, account/position/balance/order lookups via the webull CLI, integrating Webull data into agents/scripts, understanding the CLI's JSON output shape. DO NOT USE FOR: placing trades or modifying/cancelling orders (this CLI is entirely read-only)."
argument-hint: "Describe what data you need (quote, bars, fundamentals, technicals, accounts, balance, positions, orders) and for which symbol(s)/account."
---

# SKILL: Webull Market Data & Account CLI

`webull` is a read-only, symbol/timeframe-agnostic CLI (package `itl-webull`, entry point registered via `pyproject.toml`) wrapping the Webull OpenAPI SDK. It is built for both human and machine (LLM agent) consumption. It never places, modifies, or cancels orders.

Before using it: run `webull docs` (no credentials required) to get the full, current, machine-readable reference — this is the source of truth and stays in sync with the code. This SKILL.md is a static summary; prefer `webull docs` output if anything conflicts.

## Discovery

```bash
webull docs
```

Returns a JSON object describing every command, its args/options, the global options, and the JSON envelope shape. Always safe to call — does not require credentials.

## Credentials

Resolved in this order: `--app-key`/`--app-secret` CLI flags → `WEBULL_APP_KEY`/`WEBULL_APP_SECRET` env vars → `.env` file in the current working directory (`WEBULL_APP_KEY`, `WEBULL_APP_SECRET`, `WEBULL_REGION`). Region is `eu` or `us` (default `eu`). Only `docs` works without credentials — all other commands need them.

## Global Options

- `--format {json,table,csv}` — default `json`. Always use `json` for agent/script consumption.
- `--region {eu,us}` — overrides resolved region.
- `-v`/`--verbose` — show raw SDK/token logging (hidden by default; leave off for clean output).

## Commands

### `quote` — current snapshot quote(s)
```bash
webull quote AAPL TSLA MSFT
webull quote AAPL --extended-hours   # adds pre-market/after-hours fields
webull quote AAPL --overnight        # adds overnight session fields (needs separate Webull "night trading" subscription)
```
Returns price, bid/ask (+ sizes), volume, OHLC, `preClose`. Extended-hours/overnight fields are `null` unless the corresponding flag is passed (and, for overnight, unless the account has that subscription tier).

### `bars` — historical OHLCV bars
```bash
webull bars AAPL --timeframe M5 --days 5 --limit 20
webull bars AAPL --timeframe D1 --days 30 --limit 250
```
`--timeframe` one of `M1 M5 M15 M30 H1 H4 D1 W1 MN` (default `M5`). Bars are sorted ascending by timestamp.

### `fundamentals` — valuation metrics
```bash
webull fundamentals AAPL MU
```
Returns `pe_ratio`, `pb_ratio`, `ps_ratio`, `market_value`, `neg_market_value`, `dividend_yield`, `total_shares`, `outstanding_shares`, `week52_high`, `week52_low`, `turnover`, `eps`, `eps_ttm`, `bps`.

### `technicals` — computed indicators
```bash
webull technicals AAPL --timeframe D1 --days 250 --limit 250
```
Computed locally (not from Webull) from fetched bars: `sma_20`, `sma_50`, `sma_200`, `ema_12`, `ema_26`, `rsi_14`, `macd`, `macd_signal`, `macd_histogram`. Needs enough bars for the longest lookback (e.g. 200+ bars for `sma_200`) or that field is `null`.

### `docs` — machine-readable CLI reference
```bash
webull docs
```
No credentials needed. Always prefer this over guessing flags.

### `accounts` — list accounts (read-only)
```bash
webull accounts
```
Returns `account_id`, `account_type`, `currency`, `status` for each account accessible to the credentials, plus a `raw` field with the full unparsed API response (field-name coverage varies by account type/region, so `raw` is always included as a safety net). Use the `account_id` from here for `balance`/`positions`.

### `balance` — account balance/equity snapshot (read-only)
```bash
webull balance ACCOUNT_ID
```
Returns `net_liquidation`, `total_cash`, `total_market_value`, `buying_power`, `unrealized_pnl`, `realized_pnl`, `currency`, plus `raw`. `net_liquidation` is computed as `total_market_value + total_cash` (not a distinct API field). `buying_power` is resolved from the per-currency breakdown matching the account's reporting currency.

### `positions` — open positions for an account (read-only)
```bash
webull positions ACCOUNT_ID
```
Returns a list of `symbol`, `quantity`, `cost_price`, `last_price`, `unrealized_pnl`, `currency`, plus `raw`. Note: the Webull positions endpoint does not return a per-position `market_value` field — that field will be `null`; compute it as `quantity * last_price` if needed.

### `orders` — order queries: open or history (read-only)
```bash
webull orders ACCOUNT_ID --status open
webull orders ACCOUNT_ID --status history --start-date 2026-01-01 --end-date 2026-01-31
webull orders ACCOUNT_ID --status open --page-size 50
webull orders ACCOUNT_ID --status history --last-client-order-id THI82O5JB7MQ2K76LL5FSDS2CB
```
Returns a list of `client_order_id`, `order_id`, `symbol`, `side`, `status`, `order_type`, `time_in_force`, `total_quantity`, `filled_quantity`, `filled_price`, `limit_price`, `stop_price`, `place_time`, `filled_time`, plus `raw`. `--status open` (default) lists pending orders; `--status history` lists past orders (last 7 days by default, up to 6 months back with `--start-date`, format `yyyy-MM-dd`). `--page-size` is 10-100 (API default 10). Strictly read-only — there is no `place`/`cancel`/`replace` command; the Webull API rate-limits this endpoint to 40 requests/2 seconds.

**Confirmed against the official API reference** (https://developer.webull.eu/apis/docs/reference/order-history): the documented `order/history` request ONLY supports `account_id`, `start_date`, `page_size`, and cursor `last_client_order_id` — **there is no `end_date` query parameter in the real API at all.** The underlying SDK exposes a `set_end_date()` method that is not part of the documented contract and is silently ignored server-side (empirically verified: two non-overlapping `start_date`/`end_date` windows against the UAT endpoint `eu-api.uat.webullbroker.com`, `2026-01-01..2026-01-31` and `2026-06-01..2026-06-30`, both returned orders far past their requested `end_date`, up to 2026-06-16 and 2026-07-31 respectively). The CLI/client therefore treats `--end-date` as **client-side-only filtering** applied after the server responds (logs a warning listing how many rows were dropped as out-of-range), and it is not part of what gets sent to Webull.

Pagination via `--last-client-order-id` IS the documented, official mechanism — pass the response envelope's `client_order_id` from the previous page to get the next one. It only works, however, for orders placed with a real custom client order id; orders without one all share the sentinel value `"NONE_CLIENT_ORDER_ID"` in both request and response, making the cursor a no-op for those (confirmed empirically on this account, where every order has this sentinel). **Practical consequence: only the most recent `page_size` (max 100) historical orders are reliably retrievable per call for accounts that don't set custom client order ids — slicing the date range into windows to "backfill" older history does not work**, since older windows just return the same most-recent orders, clipped by the client-side `--end-date` filter.

## JSON Output Envelope (`--format json`, the default)

Every data-fetching command (`quote`, `bars`, `fundamentals`, `technicals`, `accounts`, `balance`, `positions`, `orders`) prints exactly one JSON object to stdout in this stable shape — parse this, not human-readable text:

```json
{
  "status": "ok | partial | error",
  "command": "quote | bars | fundamentals | technicals | accounts | balance | positions | orders",
  "data": "<payload or null>",
  "errors": ["human-readable warning/error strings"]
}
```

- `status: "ok"` — all requested symbols/data succeeded, `errors` is empty.
- `status: "partial"` — some symbols failed (e.g. multi-symbol `quote`/`fundamentals`), `data` has the successful ones, `errors` lists the failures.
- `status: "error"` — nothing succeeded, `data` is `null`.
- `data` shape varies by command: `quote`/`fundamentals`/`accounts` → list of objects; `bars` → `{symbol, timeframe, count, bars: [...]}`; `technicals`/`balance` → single object; `positions`/`orders` → list of objects (empty list, not `null`, if the account has none).
- No emoji or non-ASCII placeholders are used anywhere in JSON output — safe for strict JSON parsers.
- Diagnostics/SDK warnings never pollute stdout in JSON mode; they go to stderr only.

## Common Pitfalls

- `--overnight` on `quote` commonly fails with `MARKET_DATA_NOT_SUBSCRIBED` unless the account has the Webull "night trading" data subscription — treat as expected, not a bug.
- `technicals`/`bars` with `--timeframe` other than `M*` (i.e. `H1`, `H4`, `D1`, `W1`, `MN`) are internally mapped to the Webull API's timespan codes (`M60`, `M240`, `D`, `W`, `M`) — you don't need to do this mapping yourself, just pass the `TimeframeEnum` value.
- `technicals` needs sufficient historical bars for longer-period indicators (`sma_200` needs ≥200 bars) — increase `--days`/`--limit` if those fields come back `null`.
- `accounts`/`balance`/`positions`/`orders` are strictly read-only — there is no order placement, cancellation, or modification anywhere in this CLI, by design.
- `orders --status history` without `--start-date` only returns the last 7 days; the Webull API allows up to 6 months back but you must pass `--start-date` explicitly.
- **`orders --status history --end-date` is not sent to the Webull API at all** — the official endpoint has no such parameter (confirmed against https://developer.webull.eu/apis/docs/reference/order-history). `--end-date` is applied client-side only, after the server returns its (unfiltered-by-end-date) page. Use `--last-client-order-id` (the true, documented cursor param) to page through results, but note it only works for orders placed with a custom client order id — orders without one share the sentinel `"NONE_CLIENT_ORDER_ID"` and can't be paginated past. Treat this endpoint as "most recent N orders only" for such accounts, not a true historical archive.
- Order endpoints (`orders`, both open and history) share a Webull API rate limit of 40 requests/2 seconds — avoid tight polling loops.
- Global flags (`--format`, `--app-key`, etc.) must come **before** the subcommand, e.g. `webull --format table accounts`, not `webull accounts --format table`.
