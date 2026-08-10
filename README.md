# ITL.Webull.API

Production-ready Webull Market Data API client for algorithmic trading and market analysis.

## Features

✅ **HTTP Historical Data** — OHLCV bars for any timeframe (M1-MN)  
✅ **MQTT Streaming** — Real-time quotes (~250ms), ticks, snapshots  
✅ **Technical Analysis** — SMA, momentum, gaps, volume built-in  
✅ **Multi-Symbol** — Batch processing, watchlists  
✅ **Type-Safe** — Pydantic models for all data  
✅ **Error Handling** — Comprehensive logging and retry logic  
✅ **Async/Await** — Full asyncio support  

## Quick Start

```bash
# Install
pip install -r requirements.txt

# Set credentials
export WEBULL_APP_KEY="your-key"
export WEBULL_APP_SECRET="your-secret"

# Run example
python examples/integration_example.py
```

## Usage

```python
import asyncio
from itl_webull import WebullMarketFeed, TimeframeEnum

async def main():
    feed = WebullMarketFeed(app_key, app_secret)
    
    # Get technical analysis
    data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5, days=5)
    
    print(f"Price: ${data['summary']['current_price']:.2f}")
    print(f"SMA20: ${data['summary']['sma_20']:.2f}")

asyncio.run(main())
```

## Documentation

- [Setup Guide](docs/SETUP_GUIDE.md) — Complete installation and configuration
- [Examples](examples/) — Working code samples
- [API Reference](src/itl_webull/) — Source code documentation

## Installation

### From PyPI (when published)
```bash
pip install itl-webull
```

### From source
```bash
git clone https://github.com/ITlusions/ITL.Webull.API.git
cd ITL.Webull.API
pip install -e .
```

## Requirements

- Python 3.8+
- Webull OpenAPI account with market data subscription
- Active internet connection for API/MQTT

## Project Structure

```
ITL.Webull.API/
├── src/itl_webull/          # Core package
│   ├── client.py            # Main API clients
│   ├── models.py            # Data models
│   └── constants.py         # Enums and constants
├── examples/                # Usage examples
├── docs/                    # Documentation
└── tests/                   # Test suite
```

## License

MIT License — See LICENSE file for details

## Support

- [Webull Developer Portal](https://developer.webull.eu/)
- [Issues](https://github.com/ITlusions/ITL.Webull.API/issues)
- [Documentation](docs/SETUP_GUIDE.md)

---

**Status**: ✅ Production-Ready  
**Python**: 3.8+  
**Maintained by**: ITL Platform Team
