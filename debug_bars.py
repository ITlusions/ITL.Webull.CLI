"""
Debug script to see raw Webull API historical bar response
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from webull.core.client import ApiClient
from webull.data.common.category import Category
from webull.data.data_client import DataClient
import json
import os

env_path = Path(__file__).parent / ".env"
if env_path.exists():
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())

app_key = os.environ["WEBULL_APP_KEY"]
app_secret = os.environ["WEBULL_APP_SECRET"]
region = os.environ.get("WEBULL_REGION", "eu")

api_client = ApiClient(app_key, app_secret, region)
data_client = DataClient(api_client)

res = data_client.market_data.get_history_bar("AAPL", Category.US_STOCK.name, "M5", 5)
print(f"Status: {res.status_code}")
data = res.json()
print(json.dumps(data, indent=2)[:2000])
