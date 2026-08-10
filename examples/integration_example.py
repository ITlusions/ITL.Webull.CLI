"""
NexusTrade Webull Integration Example

Shows how to integrate Webull market data with trading analysis agents.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

# Add src to path for local development
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from itl_webull import (
    WebullMarketFeed,
    TimeframeEnum,
    WebullStreamingClient,
)


# ============================================================================
# Setup: Get your credentials at https://developer.webull.eu/
# ============================================================================

def load_credentials() -> tuple[str, str]:
    """Load credentials from environment or .env file."""
    app_key = os.getenv("WEBULL_APP_KEY")
    app_secret = os.getenv("WEBULL_APP_SECRET")
    
    if not app_key or not app_secret:
        raise ValueError(
            "Set WEBULL_APP_KEY and WEBULL_APP_SECRET environment variables. "
            "Get credentials at: https://developer.webull.eu/"
        )
    
    return app_key, app_secret


# ============================================================================
# Example 1: Fetch Technical Analysis Data
# ============================================================================

async def example_technical_analysis():
    """Fetch OHLCV bars and calculate technical indicators."""
    app_key, app_secret = load_credentials()
    feed = WebullMarketFeed(app_key, app_secret)
    
    # Get 5-minute candles for the last 5 days
    data = await feed.get_analysis_data(
        symbol="AAPL",
        timeframe=TimeframeEnum.M5,
        days=5,
    )
    
    print("=" * 70)
    print("Technical Analysis: AAPL (5-minute timeframe)")
    print("=" * 70)
    print(json.dumps(data["summary"], indent=2))
    
    # Use this in your NexusTrade analysis
    last_close = data["summary"]["last_close"]
    current_price = data["summary"]["current_price"]
    change_pct = ((current_price - last_close) / last_close * 100)
    
    print(f"\nPrice Change: ${change_pct:+.2f}% ({last_close} → {current_price})")
    print(f"Bid-Ask Spread: {data['summary']['spread_pct']:.4f}%")


# ============================================================================
# Example 2: Multi-Symbol Watchlist
# ============================================================================

async def example_watchlist():
    """Fetch data for multiple symbols (useful for screening)."""
    app_key, app_secret = load_credentials()
    feed = WebullMarketFeed(app_key, app_secret)
    
    # Popular tech stocks
    watchlist = ["AAPL", "TSLA", "MSFT", "GOOGL", "NVDA"]
    
    results = await feed.multi_symbol_analysis(watchlist, TimeframeEnum.M5)
    
    print("\n" + "=" * 70)
    print("Watchlist Summary")
    print("=" * 70)
    
    for data in results:
        if "error" in data:
            print(f"{data.get('symbol', '?')}: {data['error']}")
            continue
        
        summary = data["summary"]
        price = summary["current_price"]
        sma_20 = summary["sma_20"]
        
        above_sma = "✓" if sma_20 and price > sma_20 else "✗"
        
        print(
            f"{data['symbol']:6} | Price: ${price:8.2f} | "
            f"SMA20: ${sma_20:8.2f} | Above: {above_sma}"
        )


# ============================================================================
# Example 3: Real-Time Streaming (MQTT)
# ============================================================================

async def example_streaming():
    """Stream real-time quotes for active monitoring."""
    app_key, app_secret = load_credentials()
    
    # Create streaming client
    stream = WebullStreamingClient(
        app_key=app_key,
        app_secret=app_secret,
        session_id="nexustrade-stream-001",
        region="eu",
    )
    
    # Define callbacks for different data types
    def on_connect(client, api_client, session_id):
        print(f"\n[STREAM] Connected (session={session_id})")
    
    def on_quotes(topic, quotes):
        """Called when QUOTE messages arrive."""
        for quote in quotes:
            print(
                f"[QUOTE] {quote.symbol} @ ${quote.price:.2f} "
                f"(bid: ${quote.bid:.2f}, ask: ${quote.ask:.2f}) "
                f"vol: {quote.volume:,}"
            )
    
    def on_snapshot(topic, snapshots):
        """Called when SNAPSHOT (end-of-bar) arrives."""
        for snap in snapshots:
            print(
                f"[SNAP] {snap.symbol} high: ${snap.high:.2f}, "
                f"low: ${snap.low:.2f}, close: ${snap.price:.2f}"
            )
    
    def on_ticks(topic, ticks):
        """Called when individual TICK (trade) data arrives."""
        for tick in ticks:
            side = "BUY " if tick.side == "BUY" else "SELL"
            print(f"[TICK] {tick.symbol} {side} {tick.size:,} @ ${tick.price:.2f}")
    
    def on_error(message):
        print(f"[ERROR] {message}")
    
    # Attach callbacks
    stream.on_connect_success = on_connect
    stream.on_quotes_message = on_quotes
    stream.on_snapshot_message = on_snapshot
    stream.on_tick_message = on_ticks
    stream.on_error = on_error
    
    # Subscribe to symbols
    symbols = ["AAPL", "TSLA", "SPY"]
    stream.subscribe(symbols, types=["QUOTE", "SNAPSHOT", "TICK"])
    
    print(f"Streaming {symbols}... (Ctrl+C to stop)")
    
    # Run streaming for 60 seconds (or until Ctrl+C)
    try:
        loop = asyncio.get_event_loop()
        await asyncio.sleep(60)  # Stream for 60 seconds
    except KeyboardInterrupt:
        print("\nStopping stream...")
    finally:
        stream.stop_streaming()


# ============================================================================
# Example 4: Integration with NexusTrade Agent
# ============================================================================

async def nexustrade_agent_integration():
    """
    Example of how to feed Webull data into NexusTrade analysis.
    
    This would typically be called periodically (e.g., every 5 minutes)
    to refresh analysis and feed new signals to the agent.
    """
    app_key, app_secret = load_credentials()
    feed = WebullMarketFeed(app_key, app_secret)
    
    print("\n" + "=" * 70)
    print("NexusTrade Agent: Webull Data Feed")
    print("=" * 70)
    
    # Step 1: Get technical data
    symbol = "AAPL"
    data = await feed.get_analysis_data(symbol, TimeframeEnum.M5, days=5)
    
    if "error" in data:
        print(f"Error: {data['error']}")
        return
    
    # Step 2: Extract signals for NexusTrade
    summary = data["summary"]
    bars = data["bars"]
    
    # Simple momentum detection
    recent_closes = [b["close"] for b in bars[-10:]]
    momentum = recent_closes[-1] - recent_closes[0]
    momentum_direction = "BULLISH" if momentum > 0 else "BEARISH"
    
    # Gap detection
    gap = bars[-1]["open"] - bars[-2]["close"] if len(bars) > 1 else 0
    gap_pct = (gap / bars[-2]["close"] * 100) if len(bars) > 1 else 0
    
    # Build analysis packet for agent
    analysis = {
        "symbol": symbol,
        "timestamp": bars[-1]["timestamp"],
        "price": summary["current_price"],
        "trend": momentum_direction,
        "momentum": momentum,
        "gap_pct": gap_pct,
        "sma_20": summary["sma_20"],
        "sma_50": summary["sma_50"],
        "spread_pct": summary["spread_pct"],
        "recommendation": None,
    }
    
    # Step 3: Simple trading logic (your NexusTrade rules)
    price = summary["current_price"]
    sma_20 = summary["sma_20"]
    spread = summary["spread_pct"]
    
    if sma_20 and price > sma_20 and momentum > 0 and abs(gap_pct) < 2:
        if spread < 0.5:  # Good liquidity
            analysis["recommendation"] = "BUY"
            analysis["confidence"] = 0.75
        else:
            analysis["recommendation"] = "WAIT"  # Spread too wide
    elif momentum < -10:
        analysis["recommendation"] = "SELL"
        analysis["confidence"] = 0.60
    else:
        analysis["recommendation"] = "HOLD"
        analysis["confidence"] = 0.40
    
    # Print analysis
    print(f"\nSymbol: {analysis['symbol']}")
    print(f"Price: ${analysis['price']:.2f}")
    print(f"Trend: {analysis['trend']} (momentum: {analysis['momentum']:+.2f})")
    print(f"Gap: {analysis['gap_pct']:+.2f}%")
    print(f"SMA20: ${analysis['sma_20']:.2f}")
    print(f"Bid-Ask Spread: {analysis['spread_pct']:.4f}%")
    print(f"\n>>> RECOMMENDATION: {analysis['recommendation']}")
    
    return analysis


# ============================================================================
# Example 5: Continuous Monitoring Loop
# ============================================================================

async def continuous_monitoring():
    """
    Continuously monitor a symbol and feed updates to NexusTrade.
    
    Run this in the background to get periodic analysis updates.
    """
    app_key, app_secret = load_credentials()
    feed = WebullMarketFeed(app_key, app_secret)
    
    symbols = ["AAPL", "TSLA", "SPY"]
    interval_seconds = 300  # Update every 5 minutes
    
    print(f"\nContinuous Monitoring: {symbols}")
    print(f"Update interval: {interval_seconds}s")
    print("=" * 70)
    
    iteration = 0
    while True:
        try:
            iteration += 1
            print(f"\n[Iteration {iteration}] {asyncio.get_event_loop().time()}")
            
            results = await feed.multi_symbol_analysis(symbols, TimeframeEnum.M5)
            
            for data in results:
                if "error" in data:
                    print(f"{data.get('symbol', '?')}: ERROR")
                    continue
                
                summary = data["summary"]
                price = summary["current_price"]
                sma_20 = summary["sma_20"]
                
                status = "📈" if price > sma_20 else "📉" if sma_20 else "❓"
                print(
                    f"{data['symbol']:6} {status} ${price:8.2f} "
                    f"(sma20: ${sma_20:8.2f})"
                )
            
            # Wait for next update
            await asyncio.sleep(interval_seconds)
        
        except KeyboardInterrupt:
            print("\nMonitoring stopped.")
            break
        except Exception as e:
            print(f"Error in monitoring loop: {e}")
            await asyncio.sleep(10)  # Brief pause before retry


# ============================================================================
# Main
# ============================================================================

async def main():
    """Run examples."""
    print("""
╔══════════════════════════════════════════════════════════════════════════╗
║                  NexusTrade Webull Integration Examples                  ║
╚══════════════════════════════════════════════════════════════════════════╝

Before running, set environment variables:
    export WEBULL_APP_KEY="your-app-key"
    export WEBULL_APP_SECRET="your-app-secret"

Get credentials at: https://developer.webull.eu/

Ensure you have an active Webull OpenAPI market data subscription.
    """)
    
    try:
        # Uncomment the example you want to run:
        
        # Example 1: Technical analysis
        await example_technical_analysis()
        
        # Example 2: Watchlist
        await example_watchlist()
        
        # Example 3: Real-time streaming (MQTT)
        # await example_streaming()
        
        # Example 4: NexusTrade integration
        # await nexustrade_agent_integration()
        
        # Example 5: Continuous monitoring
        # await continuous_monitoring()
    
    except ValueError as e:
        print(f"❌ Configuration Error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
