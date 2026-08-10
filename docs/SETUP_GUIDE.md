# Webull API Integration for NexusTrade

Complete setup guide for integrating Webull market data with NexusTrade trading analysis agents.

## Quick Start

### 1. Get Webull API Credentials

1. Visit [Webull Developer Portal](https://developer.webull.eu/)
2. Sign up or log in
3. Create an **OpenAPI Application**
   - Application Type: "Data & Trading"
   - Region: EU or US (match your region)
4. Copy your **App Key** and **App Secret**

### 2. Subscribe to Market Data

- Visit your Webull developer account dashboard
- Select **Market Data API** → **Subscribe**
- Choose plan (free tier available for limited data)
- Activate subscription for US stocks (required for AAPL, TSLA, etc.)

### 3. Install Dependencies

```bash
# Core Webull SDK
pip install webull-openapi-python-sdk

# Required by trading integration
pip install pydantic asyncio

# Optional: MQTT streaming (auto-installed with SDK)
pip install paho-mqtt
```

### 4. Set Environment Variables

**Linux/macOS:**
```bash
export WEBULL_APP_KEY="your-app-key-here"
export WEBULL_APP_SECRET="your-app-secret-here"
```

**Windows PowerShell:**
```powershell
$env:WEBULL_APP_KEY = "your-app-key-here"
$env:WEBULL_APP_SECRET = "your-app-secret-here"
```

**Or create `.env` file** (load with python-dotenv):
```
WEBULL_APP_KEY=your-app-key-here
WEBULL_APP_SECRET=your-app-secret-here
WEBULL_REGION=eu
```

### 5. Test the Connection

```bash
python webull_integration_example.py
```

Expected output:
```
Technical Analysis: AAPL (5-minute timeframe)
{
  "last_close": 250.15,
  "current_price": 250.42,
  "high_52w": 255.89,
  ...
}
```

---

## API Overview

### Market Data API — HTTP Historical Data

Fetch historical bars, snapshots, and quotes via HTTP REST.

**Supported Timeframes:**
- M1, M5, M15, M30 (minutes)
- H1, H4 (hours)
- D1 (daily)
- W1 (weekly)
- MN (monthly)

**Rate Limits:**
- 30 requests/second per API key
- 1000 bars per request
- Historical data available for last 2 years

**Example: Fetch 1-minute bars for AAPL**
```python
import asyncio
from webull_market_data import WebullHistoricalClient, TimeframeEnum

async def fetch_bars():
    client = WebullHistoricalClient(
        app_key="YOUR_KEY",
        app_secret="YOUR_SECRET",
        region="eu"
    )
    
    bars = await client.get_bars(
        symbol="AAPL",
        timeframe=TimeframeEnum.M1,
        days=5,
        limit=1000
    )
    
    for bar in bars[-5:]:  # Last 5 bars
        print(f"{bar.timestamp} OHLCV: "
              f"{bar.open:.2f} {bar.high:.2f} "
              f"{bar.low:.2f} {bar.close:.2f} "
              f"{bar.volume}")

asyncio.run(fetch_bars())
```

### Streaming API — Real-Time MQTT Data

Stream live quotes, snapshots, and tick data via MQTT.

**Subscription Types:**
- `QUOTE` — Real-time bid/ask quotes (frequency: ~250ms)
- `SNAPSHOT` — End-of-bar summary (at bar close)
- `TICK` — Individual trades (immediate)

**Example: Stream real-time quotes**
```python
from webull_market_data import WebullStreamingClient

client = WebullStreamingClient(
    app_key="YOUR_KEY",
    app_secret="YOUR_SECRET",
    session_id="nexustrade-session-1",
    region="eu"
)

def on_quotes(topic, quotes):
    for quote in quotes:
        print(f"{quote.symbol} @ ${quote.price} "
              f"bid: ${quote.bid} ask: ${quote.ask}")

client.on_quotes_message = on_quotes
client.subscribe(["AAPL", "TSLA"], types=["QUOTE"])
client.start_streaming()  # Blocking call
```

---

## Integration Patterns

### Pattern 1: Periodic Analysis (Polling)

Best for: Intraday swing trading, hourly signals

```python
async def periodic_analysis():
    feed = WebullMarketFeed(app_key, app_secret)
    
    while True:
        # Every 5 minutes
        data = await feed.get_analysis_data("AAPL", timeframe=TimeframeEnum.M5)
        
        # Feed to NexusTrade agent
        recommendation = analyze_for_trading(data)
        execute_if_signal(recommendation)
        
        await asyncio.sleep(300)
```

### Pattern 2: Live Streaming (MQTT)

Best for: Day trading, high-frequency scalping

```python
stream = WebullStreamingClient(app_key, app_secret, session_id="stream-1")

def on_new_quote(topic, quotes):
    for quote in quotes:
        # High-frequency analysis every 250ms
        if should_trade(quote):
            execute_trade(quote)

stream.on_quotes_message = on_new_quote
stream.subscribe(["AAPL"], types=["QUOTE"])
stream.start_streaming()  # Blocking
```

### Pattern 3: Hybrid (Polling + Streaming)

Best for: Multi-timeframe analysis

```python
async def hybrid_analysis():
    feed = WebullMarketFeed(app_key, app_secret)
    stream = WebullStreamingClient(...)
    
    # Background task: Stream real-time quotes
    async def stream_task():
        await stream.start_streaming_async()
    
    # Foreground: Periodic deeper analysis
    async def analysis_task():
        while True:
            # Use stream data + historical bars for signals
            recent_quotes = stream.last_quotes
            historical = await feed.get_analysis_data(...)
            
            combined_analysis(recent_quotes, historical)
            await asyncio.sleep(300)
    
    await asyncio.gather(stream_task(), analysis_task())
```

---

## NexusTrade Agent Integration

### Feeding Webull Data to Existing Agents

**1. Create data adapter:**

```python
# In your NexusTrade agent
from webull_market_data import WebullMarketFeed, TimeframeEnum

class WebullDataAdapter:
    def __init__(self, agent):
        self.agent = agent
        self.feed = WebullMarketFeed(
            app_key=os.getenv("WEBULL_APP_KEY"),
            app_secret=os.getenv("WEBULL_APP_SECRET")
        )
    
    async def fetch_data_for_analysis(self, ticker):
        """Fetch Webull data and format for NexusTrade agent"""
        data = await self.feed.get_analysis_data(
            symbol=ticker,
            timeframe=TimeframeEnum.M5,
            days=5
        )
        
        # Convert to agent-compatible format
        return {
            "symbol": ticker,
            "bars": data["bars"],
            "current_price": data["summary"]["current_price"],
            "sma_20": data["summary"]["sma_20"],
            "sma_50": data["summary"]["sma_50"],
            "momentum": self._calculate_momentum(data["bars"]),
        }
    
    def _calculate_momentum(self, bars):
        closes = [b["close"] for b in bars[-10:]]
        return closes[-1] - closes[0]
```

**2. Add to your agent's data pipeline:**

```python
async def analyze_with_webull(ticker):
    adapter = WebullDataAdapter(your_agent)
    market_data = await adapter.fetch_data_for_analysis(ticker)
    
    # Feed to existing NexusTrade analysis
    result = await your_agent.analyze(market_data)
    return result
```

---

## Common Workflows

### Watchlist Monitoring

```python
watchlist = ["AAPL", "TSLA", "MSFT", "GOOGL", "NVDA"]

async def monitor_watchlist():
    feed = WebullMarketFeed(app_key, app_secret)
    
    results = await feed.multi_symbol_analysis(watchlist, TimeframeEnum.M5)
    
    for data in results:
        summary = data["summary"]
        if summary["current_price"] > summary["sma_20"]:
            print(f"🚀 {data['symbol']}: Above SMA20")
        else:
            print(f"📉 {data['symbol']}: Below SMA20")
```

### Gap Detection (Pre-Market)

```python
async def detect_gaps():
    feed = WebullMarketFeed(app_key, app_secret)
    
    # Get previous close + today's open
    today_bars = await feed.historical.get_bars("AAPL", TimeframeEnum.D1, days=2)
    
    if len(today_bars) >= 2:
        yesterday_close = today_bars[-2].close
        today_open = today_bars[-1].open
        gap_pct = (today_open - yesterday_close) / yesterday_close * 100
        
        if abs(gap_pct) > 2:
            print(f"Gap detected: {gap_pct:+.2f}%")
```

### Volume Spike Alert

```python
async def volume_spike_alert():
    feed = WebullMarketFeed(app_key, app_secret)
    
    bars = await feed.historical.get_bars("AAPL", TimeframeEnum.M5, days=5)
    
    avg_volume = sum(b.volume for b in bars) / len(bars)
    latest_volume = bars[-1].volume
    
    if latest_volume > avg_volume * 2:
        print(f"📊 Volume spike: {latest_volume:,} (avg: {avg_volume:,.0f})")
```

---

## Error Handling

### Common Errors

| Error | Cause | Fix |
|-------|-------|-----|
| 403 Forbidden | No market data subscription | Subscribe via Webull developer portal |
| 401 Unauthorized | Invalid API key/secret | Check credentials, ensure they're not expired |
| 429 Too Many Requests | Rate limit exceeded | Reduce request frequency (max 30/sec) |
| Connection timeout | MQTT connection failed | Check network, firewall, MQTT endpoint |
| No data returned | Symbol doesn't exist or market closed | Verify symbol code (e.g., "AAPL") |

### Graceful Error Handling

```python
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
    data = await feed.get_analysis_data("AAPL")
except ValueError as e:
    logger.error(f"Invalid symbol: {e}")
except ConnectionError as e:
    logger.error(f"Connection failed: {e}")
except Exception as e:
    logger.exception(f"Unexpected error: {e}")
```

---

## Performance Optimization

### Batch Requests (Faster)

```python
# Instead of this (slow):
for symbol in ["AAPL", "TSLA", "MSFT"]:
    data = await feed.get_analysis_data(symbol)

# Do this (fast):
results = await feed.multi_symbol_analysis(["AAPL", "TSLA", "MSFT"])
```

### Caching Historical Data

```python
from functools import lru_cache
from datetime import datetime, timedelta

class CachedWebullFeed:
    def __init__(self, feed):
        self.feed = feed
        self.cache = {}
        self.cache_ttl = timedelta(minutes=5)
    
    async def get_bars(self, symbol, timeframe):
        cache_key = f"{symbol}:{timeframe}"
        
        if cache_key in self.cache:
            cached_data, timestamp = self.cache[cache_key]
            if datetime.now() - timestamp < self.cache_ttl:
                return cached_data
        
        data = await self.feed.historical.get_bars(symbol, timeframe)
        self.cache[cache_key] = (data, datetime.now())
        return data
```

### Concurrent Requests

```python
import asyncio

async def concurrent_analysis():
    feed = WebullMarketFeed(app_key, app_secret)
    
    # Run 5 analyses in parallel
    tasks = [
        feed.get_analysis_data(symbol, TimeframeEnum.M5)
        for symbol in ["AAPL", "TSLA", "MSFT", "GOOGL", "NVDA"]
    ]
    
    results = await asyncio.gather(*tasks)
    return results
```

---

## Monitoring & Logging

### Enable Debug Logging

```python
import logging

# Enable all logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Or specific module
logging.getLogger("webull_market_data").setLevel(logging.DEBUG)
```

### Stream Health Check

```python
async def health_check():
    stream = WebullStreamingClient(...)
    
    last_message_time = datetime.now()
    
    def on_message(topic, data):
        nonlocal last_message_time
        last_message_time = datetime.now()
    
    stream.on_quotes_message = on_message
    stream.subscribe(["AAPL"])
    
    # Monitor connection
    while True:
        await asyncio.sleep(10)
        elapsed = (datetime.now() - last_message_time).total_seconds()
        
        if elapsed > 30:
            logger.warning(f"No data for {elapsed}s - reconnecting")
            stream.stop_streaming()
            # Reconnect logic here
```

---

## Testing

### Unit Test Example

```python
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_get_bars():
    with patch('webull_market_data.DataClient') as mock_client:
        # Mock API response
        mock_client.return_value.market_data.get_history_bar.return_value.status_code = 200
        mock_client.return_value.market_data.get_history_bar.return_value.json.return_value = {
            "data": [
                {"t": 1691234567000, "o": 150, "h": 152, "l": 150, "c": 151, "v": 100000}
            ]
        }
        
        client = WebullHistoricalClient("test_key", "test_secret")
        bars = await client.get_bars("AAPL", TimeframeEnum.M1)
        
        assert len(bars) == 1
        assert bars[0].symbol == "AAPL"
        assert bars[0].close == 151
```

---

## Troubleshooting

### SDK Import Issues

```bash
# Ensure SDK is installed
pip install --upgrade webull-openapi-python-sdk

# Verify installation
python -c "import webull; print(webull.__version__)"
```

### MQTT Connection Failures

```python
# Check endpoint
stream = WebullStreamingClient(
    app_key=app_key,
    app_secret=app_secret,
    session_id="test",
    region="eu",  # Ensure correct region
    mqtt_endpoint="mqtt-eu.webull.com:8883"  # Explicit endpoint
)
```

### No Data Returned

```python
# Verify subscription is active
# Visit: https://developer.webull.eu/

# Verify market hours (9:30 AM - 4:00 PM ET)
from datetime import datetime
now = datetime.now()
market_open = now.replace(hour=9, minute=30)
market_close = now.replace(hour=16, minute=0)
is_trading = market_open <= now <= market_close
```

---

## Rate Limits & Quotas

| Resource | Limit | Applies To |
|----------|-------|-----------|
| Requests/second | 30 | HTTP API only |
| Bars per request | 1000 | Historical data |
| Symbols per subscription | Unlimited | Streaming |
| Historical depth | 2 years | D1+ timeframes |
| Real-time symbols | 500 | Per session |

---

## Next Steps

1. ✅ Set up credentials
2. ✅ Install dependencies
3. ✅ Run `webull_integration_example.py`
4. ✅ Integrate with your NexusTrade agent
5. ✅ Deploy to production

For issues or questions:
- [Webull Developer Docs](https://developer.webull.eu/apis/docs/)
- Check logs: `logging.getLogger("webull_market_data").setLevel(logging.DEBUG)`
