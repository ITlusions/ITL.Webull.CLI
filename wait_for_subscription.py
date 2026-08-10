"""
Webull Subscription Activation Monitor

Continuously checks if your market data subscription is active.
Useful when waiting for subscription approval/activation.
"""

import asyncio
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent / "src"))

from itl_webull.client import WebullHistoricalClient


async def check_subscription_status(app_key: str, app_secret: str, region: str = "eu"):
    """
    Test if market data subscription is active.
    Returns True if active, False if not subscribed.
    """
    client = WebullHistoricalClient(app_key, app_secret, region=region)
    
    try:
        result = await client.get_snapshot("AAPL")
        return result is not None
    except Exception as e:
        if "NOT_SUBSCRIBED" in str(e):
            return False
        raise  # Re-raise unexpected errors


async def monitor_subscription(app_key: str, app_secret: str, region: str = "eu", check_interval: int = 60):
    """
    Monitor subscription status until it becomes active.
    
    Args:
        check_interval: Seconds between checks (default: 60)
    """
    print("\n" + "="*60)
    print("⏱️  Webull Subscription Activation Monitor")
    print("="*60)
    print(f"\n📋 Configuration:")
    print(f"   App Key: {app_key[:16]}...")
    print(f"   Region: {region}")
    print(f"   Check Interval: {check_interval} seconds")
    print("\n🔄 Monitoring... (Press Ctrl+C to stop)\n")
    
    attempt = 0
    start_time = datetime.now()
    
    while True:
        attempt += 1
        check_time = datetime.now()
        elapsed = (check_time - start_time).total_seconds()
        
        print(f"[{check_time.strftime('%H:%M:%S')}] Check #{attempt} (elapsed: {elapsed:.0f}s)...", end=" ", flush=True)
        
        try:
            is_active = await check_subscription_status(app_key, app_secret, region)
            
            if is_active:
                print("✅ ACTIVE!")
                print("\n" + "="*60)
                print("🎉 SUCCESS! Your subscription is now active!")
                print("="*60)
                print("\n✅ You can now use the Webull API to fetch market data.")
                print("✅ Run test_live.py again to verify full functionality.")
                print("\n📊 Ready to start trading analysis!\n")
                return True
            else:
                print("⏳ Not yet active")
                
        except Exception as e:
            print(f"❌ Error: {e}")
            print("   Continuing to monitor...")
        
        # Wait before next check
        await asyncio.sleep(check_interval)


def main():
    import os
    
    app_key = os.getenv("WEBULL_APP_KEY") or "411d58311160ac679d5c4710688e21d8"
    app_secret = os.getenv("WEBULL_APP_SECRET") or "b3990006f7ebb95a8159534b93ffcc1c"
    region = os.getenv("WEBULL_REGION") or "eu"
    
    # Check interval in seconds (default: 60 seconds = 1 minute)
    check_interval = int(os.getenv("CHECK_INTERVAL", "60"))
    
    try:
        asyncio.run(monitor_subscription(app_key, app_secret, region, check_interval))
    except KeyboardInterrupt:
        print("\n\n⚠️  Monitoring stopped by user.")
        print("💡 Run this script again anytime to check status.\n")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
