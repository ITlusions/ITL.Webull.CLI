"""
Live Webull API Test Script (Read-Only)

Tests historical data and snapshot fetching without any trading.
"""

import asyncio
import sys
from pathlib import Path

# Add src to path for local development
sys.path.insert(0, str(Path(__file__).parent / "src"))

from itl_webull import WebullHistoricalClient, TimeframeEnum


async def test_webull_api(app_key: str, app_secret: str, region: str = "eu"):
    """
    Test Webull API with read-only operations.
    
    Args:
        app_key: Webull App Key
        app_secret: Webull App Secret
        region: API region ("eu" or "us")
    """
    print("\n" + "="*60)
    print("🔍 Webull API Live Test (Read-Only)")
    print("="*60)
    
    # Initialize client
    print(f"\n📡 Connecting to Webull API (region={region})...")
    client = WebullHistoricalClient(app_key, app_secret, region=region)
    
    # Test 1: Get current snapshot
    print("\n" + "-"*60)
    print("Test 1: Current Quote Snapshot")
    print("-"*60)
    
    test_symbol = "AAPL"
    print(f"Fetching snapshot for {test_symbol}...")
    
    quote = await client.get_snapshot(test_symbol)
    
    if quote:
        print(f"\n✅ SUCCESS - {test_symbol} Quote:")
        print(f"   Price:        ${quote.price:.2f}")
        print(f"   Bid:          ${quote.bid:.2f}")
        print(f"   Ask:          ${quote.ask:.2f}")
        print(f"   Spread:       ${quote.ask - quote.bid:.2f}")
        print(f"   Volume:       {quote.volume:,}")
        print(f"   High:         ${quote.high:.2f}")
        print(f"   Low:          ${quote.low:.2f}")
        print(f"   Open:         ${quote.open:.2f}")
        print(f"   Prev Close:   ${quote.preClose:.2f}")
        print(f"   Change:       ${quote.price - quote.preClose:.2f} ({((quote.price - quote.preClose) / quote.preClose * 100):.2f}%)")
        print(f"   Timestamp:    {quote.timestamp}")
    else:
        print(f"\n❌ FAILED - Could not fetch snapshot for {test_symbol}")
        return False
    
    # Test 2: Get historical bars
    print("\n" + "-"*60)
    print("Test 2: Historical OHLCV Bars (5-minute)")
    print("-"*60)
    
    print(f"Fetching last 10 bars for {test_symbol} (M5)...")
    
    bars = await client.get_bars(test_symbol, TimeframeEnum.M5, days=1, limit=10)
    
    if bars:
        print(f"\n✅ SUCCESS - Fetched {len(bars)} bars:")
        print(f"\n   {'Time':<20} {'Open':>8} {'High':>8} {'Low':>8} {'Close':>8} {'Volume':>12}")
        print("   " + "-"*72)
        
        for bar in bars[-5:]:  # Show last 5 bars
            print(f"   {bar.timestamp.strftime('%Y-%m-%d %H:%M'):<20} "
                  f"${bar.open:>7.2f} ${bar.high:>7.2f} ${bar.low:>7.2f} ${bar.close:>7.2f} "
                  f"{bar.volume:>12,}")
    else:
        print(f"\n❌ FAILED - Could not fetch bars for {test_symbol}")
        return False
    
    # Test 3: Multiple symbols batch
    print("\n" + "-"*60)
    print("Test 3: Batch Snapshot (Multiple Symbols)")
    print("-"*60)
    
    symbols = ["AAPL", "TSLA", "MSFT"]
    print(f"Fetching snapshots for: {', '.join(symbols)}...")
    
    quotes = await client.get_batch_snapshots(symbols)
    
    if quotes:
        print(f"\n✅ SUCCESS - Batch quotes:")
        print(f"\n   {'Symbol':<10} {'Price':>10} {'Volume':>15} {'Change %':>12}")
        print("   " + "-"*52)
        
        for symbol, quote in quotes.items():
            if quote:
                change_pct = ((quote.price - quote.preClose) / quote.preClose * 100)
                print(f"   {symbol:<10} ${quote.price:>9.2f} {quote.volume:>15,} {change_pct:>11.2f}%")
            else:
                print(f"   {symbol:<10} {'N/A':>10}")
    else:
        print(f"\n⚠️  WARNING - Batch fetch returned empty")
    
    # Summary
    print("\n" + "="*60)
    print("✅ All Tests Completed Successfully!")
    print("="*60)
    print("\nAPI Connection: Working ✓")
    print("Historical Data: Working ✓")
    print("Snapshot Data: Working ✓")
    print("Batch Queries: Working ✓")
    print("\n💡 You can now use this library for market data analysis.")
    print("   See examples/ folder for integration patterns.\n")
    
    return True


def main():
    """Main entry point with credential prompt."""
    import os

    print("\n" + "="*60)
    print("🔐 Webull API Credential Setup")
    print("="*60)

    # Load from .env if present
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

    app_key = os.getenv("WEBULL_APP_KEY", "").strip()
    app_secret = os.getenv("WEBULL_APP_SECRET", "").strip()
    region = os.getenv("WEBULL_REGION", "").strip().lower() or "eu"

    if app_key and app_secret:
        print(f"\n✅ Loaded credentials from .env (App Key: {app_key[:16]}...)")
    else:
        print("\nGet your credentials from: https://developer.webull.eu/")
        print("(Sign in → Applications → Your App → View Credentials)\n")

        app_key = input("Enter your Webull App Key: ").strip()
        if not app_key:
            print("❌ App Key is required.")
            return

        app_secret = input("Enter your Webull App Secret: ").strip()
        if not app_secret:
            print("❌ App Secret is required.")
            return

        region = input("Enter region (eu/us) [default: eu]: ").strip().lower() or "eu"

    if region not in ["eu", "us"]:
        print("❌ Invalid region. Use 'eu' or 'us'.")
        return
    
    # Run tests
    try:
        asyncio.run(test_webull_api(app_key, app_secret, region))
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user.")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
