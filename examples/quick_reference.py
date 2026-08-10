"""
Webull API Quick Reference — Cheat Sheet

Copy-paste ready code snippets for common use cases.
"""

import sys
from pathlib import Path

# Add src to path for local development
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# ============================================================================
# SETUP
# ============================================================================

"""
1. Install:
   pip install itl-webull
   # OR for development: pip install -e .

2. Set environment:
   export WEBULL_APP_KEY="your-key"
   export WEBULL_APP_SECRET="your-secret"

3. Verify:
   python -c "from itl_webull import WebullMarketFeed; print('OK')"
"""

# ============================================================================
# QUICK START (Copy & Run)
# ============================================================================

import asyncio
import os
from itl_webull import WebullMarketFeed, TimeframeEnum

async def quick_start():
    """One-liner: Get current price and technical levels."""
    feed = WebullMarketFeed(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5, days=5)
    
    s = data["summary"]
    print(f"AAPL: ${s['current_price']:.2f} | "
          f"SMA20: ${s['sma_20']:.2f} | "
          f"Spread: {s['spread_pct']:.4f}%")

# asyncio.run(quick_start())


# ============================================================================
# HISTORICAL DATA
# ============================================================================

async def get_historical():
    """Fetch historical bars."""
    from itl_webull import WebullHistoricalClient, TimeframeEnum
    
    client = WebullHistoricalClient(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    # Get last 5 days of 5-minute candles
    bars = await client.get_bars("AAPL", TimeframeEnum.M5, days=5)
    
    for bar in bars[-5:]:  # Last 5
        print(f"{bar.timestamp} | O:{bar.open:.2f} H:{bar.high:.2f} "
              f"L:{bar.low:.2f} C:{bar.close:.2f} V:{bar.volume}")


# ============================================================================
# SNAPSHOT (Current Price)
# ============================================================================

async def get_current_price():
    """Get real-time snapshot."""
    from itl_webull import WebullHistoricalClient
    
    client = WebullHistoricalClient(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    quote = await client.get_snapshot("AAPL")
    
    if quote:
        print(f"{quote.symbol}: ${quote.price:.2f}")
        print(f"  Bid: ${quote.bid:.2f} x {quote.bid_size:,}")
        print(f"  Ask: ${quote.ask:.2f} x {quote.ask_size:,}")
        print(f"  Spread: ${quote.ask - quote.bid:.4f}")


# ============================================================================
# REAL-TIME STREAMING (MQTT)
# ============================================================================

async def stream_quotes():
    """Stream live quotes."""
    from itl_webull import WebullStreamingClient
    
    stream = WebullStreamingClient(
        app_key=os.getenv("WEBULL_APP_KEY"),
        app_secret=os.getenv("WEBULL_APP_SECRET"),
        session_id="nexustrade-1",
        region="eu"
    )
    
    def on_quote(topic, quotes):
        for q in quotes:
            print(f"{q.symbol}: ${q.price:.2f} (bid: ${q.bid:.2f}, ask: ${q.ask:.2f})")
    
    stream.on_quotes_message = on_quote
    stream.subscribe(["AAPL", "TSLA"], types=["QUOTE"])
    
    # Runs until Ctrl+C
    stream.start_streaming()


# ============================================================================
# TECHNICAL INDICATORS
# ============================================================================

async def simple_sma():
    """Calculate 20-day and 50-day SMA."""
    feed = WebullMarketFeed(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    data = await feed.get_analysis_data("AAPL", TimeframeEnum.D1, days=60)
    
    summary = data["summary"]
    print(f"SMA20: ${summary['sma_20']:.2f}")
    print(f"SMA50: ${summary['sma_50']:.2f}")
    
    # Trend signal
    price = summary["current_price"]
    if price > summary["sma_20"] > summary["sma_50"]:
        print("✅ Strong uptrend")
    elif price < summary["sma_20"] < summary["sma_50"]:
        print("❌ Strong downtrend")
    else:
        print("⚠️  Consolidating")


# ============================================================================
# MOMENTUM (Price Change)
# ============================================================================

async def momentum():
    """Measure momentum over last N candles."""
    feed = WebullMarketFeed(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5, days=1)
    
    bars = data["bars"]
    
    # 10-bar momentum
    momentum_10 = bars[-1]["close"] - bars[-11]["close"] if len(bars) > 10 else 0
    
    # Momentum %
    momentum_pct = (momentum_10 / bars[-11]["close"] * 100) if len(bars) > 10 else 0
    
    print(f"10-bar momentum: {momentum_10:+.2f} ({momentum_pct:+.2f}%)")


# ============================================================================
# GAP DETECTION
# ============================================================================

async def detect_gaps():
    """Find gap up/down from previous close."""
    from itl_webull import WebullHistoricalClient, TimeframeEnum
    
    client = WebullHistoricalClient(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    bars = await client.get_bars("AAPL", TimeframeEnum.D1, days=10)
    
    for i in range(1, len(bars)):
        prev_close = bars[i-1].close
        curr_open = bars[i].open
        gap = curr_open - prev_close
        gap_pct = (gap / prev_close * 100)
        
        if abs(gap_pct) > 1:  # >1% gap
            direction = "GAP UP ⬆️ " if gap > 0 else "GAP DOWN ⬇️"
            print(f"{bars[i].timestamp.date()} {direction} {gap_pct:+.2f}%")


# ============================================================================
# VOLUME ANALYSIS
# ============================================================================

async def volume_analysis():
    """Compare current volume to average."""
    feed = WebullMarketFeed(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5, days=5)
    
    bars = data["bars"]
    
    avg_volume = sum(b["volume"] for b in bars) / len(bars)
    latest_volume = bars[-1]["volume"]
    volume_ratio = latest_volume / avg_volume
    
    print(f"Current volume: {latest_volume:,}")
    print(f"Average volume: {avg_volume:,.0f}")
    print(f"Ratio: {volume_ratio:.2f}x")
    
    if volume_ratio > 1.5:
        print("📊 Volume spike detected!")


# ============================================================================
# WATCHLIST SCAN
# ============================================================================

async def scan_watchlist():
    """Quick scan of multiple symbols."""
    feed = WebullMarketFeed(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    symbols = ["AAPL", "TSLA", "MSFT", "GOOGL", "NVDA"]
    
    results = await feed.multi_symbol_analysis(symbols, TimeframeEnum.M5)
    
    print("Symbol | Price    | SMA20    | Signal")
    print("-------|----------|----------|--------")
    
    for data in results:
        if "error" in data:
            continue
        
        s = data["summary"]
        price = s["current_price"]
        sma20 = s["sma_20"]
        
        signal = "🚀 BUY" if price > sma20 else "📉 SELL" if sma20 else "? UNKNOWN"
        
        print(f"{data['symbol']:6} | "
              f"${price:8.2f} | "
              f"${sma20:8.2f} | "
              f"{signal}")


# ============================================================================
# INTEGRATION: Feed to Trading Agent
# ============================================================================

async def feed_to_agent():
    """Format Webull data for NexusTrade agent."""
    feed = WebullMarketFeed(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5, days=5)
    
    # Format for agent
    signal = {
        "ticker": data["symbol"],
        "price": data["summary"]["current_price"],
        "sma_20": data["summary"]["sma_20"],
        "sma_50": data["summary"]["sma_50"],
        "spread_pct": data["summary"]["spread_pct"],
        "volume": data["summary"]["avg_volume"],
    }
    
    # Your agent logic
    if (signal["price"] > signal["sma_20"] and 
        signal["spread_pct"] < 0.5):
        recommendation = "BUY"
    else:
        recommendation = "HOLD"
    
    print(f"{signal['ticker']}: {recommendation}")
    return signal


# ============================================================================
# CONTINUOUS MONITORING
# ============================================================================

async def monitor_continuously():
    """Keep updating every 5 minutes."""
    import time
    
    feed = WebullMarketFeed(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    symbols = ["AAPL"]
    
    while True:
        try:
            results = await feed.multi_symbol_analysis(symbols, TimeframeEnum.M5)
            
            for data in results:
                if "error" not in data:
                    s = data["summary"]
                    print(f"[{time.strftime('%H:%M:%S')}] "
                          f"{data['symbol']}: ${s['current_price']:.2f}")
            
            await asyncio.sleep(300)  # 5 minutes
        
        except KeyboardInterrupt:
            print("Stopped")
            break
        except Exception as e:
            print(f"Error: {e}")
            await asyncio.sleep(10)


# ============================================================================
# ERROR HANDLING
# ============================================================================

async def safe_data_fetch():
    """Fetch with error handling."""
    feed = WebullMarketFeed(
        os.getenv("WEBULL_APP_KEY"),
        os.getenv("WEBULL_APP_SECRET")
    )
    
    try:
        data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5)
        
        if "error" in data:
            print(f"❌ {data['error']}")
            return None
        
        return data["summary"]
    
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
        return None
    except ConnectionError as e:
        print(f"❌ Connection failed: {e}")
        return None
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return None


# ============================================================================
# CLASS REFERENCE
# ============================================================================

"""
WebullHistoricalClient
├─ async get_bars(symbol, timeframe, days, limit) -> List[CandleData]
├─ async get_snapshot(symbol) -> QuoteData | None
└─ async get_batch_snapshots(symbols) -> Dict[str, QuoteData]

WebullStreamingClient
├─ subscribe(symbols, types=["QUOTE", "SNAPSHOT", "TICK"])
├─ unsubscribe(symbols)
├─ start_streaming() -> None  (blocking)
├─ async start_streaming_async()
├─ stop_streaming()
├─ on_quotes_message: Callable
├─ on_snapshot_message: Callable
├─ on_tick_message: Callable
├─ on_connect_success: Callable
└─ on_error: Callable

WebullMarketFeed
├─ async get_analysis_data(symbol, timeframe, days) -> Dict
│   └─ summary: {current_price, sma_20, sma_50, spread_pct, ...}
├─ async multi_symbol_analysis(symbols, timeframe) -> List[Dict]
└─ historical: WebullHistoricalClient

Data Models
├─ CandleData (open, high, low, close, volume, timestamp)
├─ QuoteData (price, bid, ask, volume, timestamp)
└─ TickData (price, size, side, timestamp)

TimeframeEnum: M1, M5, M15, M30, H1, H4, D1, W1, MN
"""


# ============================================================================
# COMMON PATTERNS
# ============================================================================

"""
Pattern: Get price and SMA
    data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5, days=5)
    s = data["summary"]
    if s["current_price"] > s["sma_20"]:
        print("Bullish")

Pattern: Stream live quotes
    stream = WebullStreamingClient(...)
    stream.on_quotes_message = lambda topic, quotes: print(f"Quote: {quotes[0].price}")
    stream.subscribe(["AAPL"])
    stream.start_streaming()

Pattern: Batch analysis
    results = await feed.multi_symbol_analysis(
        ["AAPL", "TSLA", "MSFT"],
        TimeframeEnum.M5
    )

Pattern: Error handling
    try:
        data = await feed.get_analysis_data(symbol, timeframe)
    except Exception as e:
        logger.error(f"Error: {e}")

Pattern: Continuous monitoring
    while True:
        data = await feed.get_analysis_data(symbol, timeframe)
        process(data)
        await asyncio.sleep(300)
"""


if __name__ == "__main__":
    # Uncomment one to test
    # asyncio.run(quick_start())
    # asyncio.run(get_historical())
    # asyncio.run(get_current_price())
    # asyncio.run(simple_sma())
    # asyncio.run(momentum())
    # asyncio.run(detect_gaps())
    # asyncio.run(volume_analysis())
    # asyncio.run(scan_watchlist())
    # asyncio.run(feed_to_agent())
    # asyncio.run(safe_data_fetch())
    
    print(__doc__)
