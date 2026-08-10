"""
Debug script to see raw Webull API response
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from webull.core.client import ApiClient
from webull.data.common.category import Category
from webull.data.data_client import DataClient
import json

print("="*60)
print("🔍 Webull API Response Debug")
print("="*60)

app_key = input("\nEnter your Webull App Key: ").strip()
app_secret = input("Enter your Webull App Secret: ").strip()
region = input("Enter region (eu/us) [default: eu]: ").strip() or "eu"

print(f"\n📡 Connecting to Webull API (region={region})...")

# Initialize SDK client
api_client = ApiClient(app_key, app_secret, region)
data_client = DataClient(api_client)

print(f"✅ Connected!\n")

# Test snapshot
print("─"*60)
print("Test: Snapshot for AAPL")
print("─"*60)

try:
    res = data_client.market_data.get_snapshot("AAPL", Category.US_STOCK.name)
    
    print(f"Status Code: {res.status_code}")
    print(f"\nRaw Response:")
    print("─"*60)
    
    data = res.json()
    print(json.dumps(data, indent=2))
    
    print("─"*60)
    print(f"\nResponse Type: {type(data)}")
    
    if isinstance(data, list) and len(data) > 0:
        print(f"First item type: {type(data[0])}")
        print(f"First item keys: {list(data[0].keys())}")
    elif isinstance(data, dict):
        print(f"Dict keys: {list(data.keys())}")
        if "data" in data:
            print(f"data type: {type(data['data'])}")
            if isinstance(data["data"], list) and len(data["data"]) > 0:
                print(f"data[0] keys: {list(data['data'][0].keys())}")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*60)
