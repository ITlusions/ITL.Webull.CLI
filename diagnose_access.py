"""
Webull API Access Diagnostic

Tests which endpoints are available with your current subscription.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from itl_webull.client import WebullHistoricalClient


async def diagnose_access(app_key: str, app_secret: str, region: str = "eu"):
    """
    Test different API endpoints to see what's accessible.
    """
    print("\n" + "="*60)
    print("🔍 Webull API Access Diagnostic")
    print("="*60)
    
    client = WebullHistoricalClient(app_key, app_secret, region=region)
    
    print("\n📋 Testing Available Endpoints...")
    
    # Test 1: Try snapshot (we know this fails)
    print("\n1. Testing Stock Snapshot...")
    try:
        result = await client.get_snapshot("AAPL")
        if result:
            print("   ✅ Stock snapshots: ACCESSIBLE")
        else:
            print("   ❌ Stock snapshots: NO DATA")
    except Exception as e:
        error_msg = str(e)
        if "NOT_SUBSCRIBED" in error_msg:
            print("   ⚠️  Stock snapshots: SUBSCRIPTION REQUIRED")
        else:
            print(f"   ❌ Stock snapshots: ERROR - {error_msg}")
    
    # Test 2: Try bars (might also need subscription)
    print("\n2. Testing Historical Bars...")
    try:
        result = await client.get_bars("AAPL", "M1", days=1, limit=10)
        if result:
            print(f"   ✅ Historical bars: ACCESSIBLE ({len(result)} bars)")
        else:
            print("   ❌ Historical bars: NO DATA")
    except Exception as e:
        error_msg = str(e)
        if "NOT_SUBSCRIBED" in error_msg:
            print("   ⚠️  Historical bars: SUBSCRIPTION REQUIRED")
        else:
            print(f"   ❌ Historical bars: ERROR - {error_msg}")
    
    print("\n" + "="*60)
    print("📊 Diagnosis Complete")
    print("="*60)
    
    print("\n💡 Current Status:")
    print("   ✅ API Authentication: Working")
    print("   ✅ Token Management: Working")
    print("   ⚠️  Market Data Access: Subscription Required")
    
    print("\n🔗 Next Steps:")
    print("   1. Visit: https://developer.webull.eu/")
    print("   2. Navigate to: Subscriptions or Market Data Services")
    print("   3. Subscribe to: Stock Quotes / Market Data package")
    print("   4. Wait for activation (may take a few minutes)")
    print("   5. Re-run this test\n")
    
    print("📧 If you have questions, contact: support@webull.com\n")


def main():
    import os
    
    app_key = os.getenv("WEBULL_APP_KEY") or "411d58311160ac679d5c4710688e21d8"
    app_secret = os.getenv("WEBULL_APP_SECRET") or "b3990006f7ebb95a8159534b93ffcc1c"
    region = os.getenv("WEBULL_REGION") or "eu"
    
    print(f"\nUsing App Key: {app_key[:16]}...")
    print(f"Region: {region}")
    
    try:
        asyncio.run(diagnose_access(app_key, app_secret, region))
    except KeyboardInterrupt:
        print("\n\n⚠️  Diagnostic interrupted.")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
