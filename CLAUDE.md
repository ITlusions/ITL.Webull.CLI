# ITL.Webull.API — Development Instructions

## Project Overview

**Type**: Python Package — Market Data API Client  
**Language**: Python 3.8+  
**Platform**: Cross-platform (Windows, Linux, macOS)  
**Status**: Production-Ready  

## Mission

Python client library for Webull OpenAPI providing HTTP-based historical market data and MQTT-based real-time streaming for NexusTrade trading analysis agents.

## Architecture

```
ITL.Webull.API/
├── src/itl_webull/              # Core package
│   ├── __init__.py              # Public API exports
│   ├── client.py                # Main client classes
│   ├── models.py                # Pydantic data models
│   └── constants.py             # Enums (TimeframeEnum, etc.)
├── examples/                    # Working code examples
│   ├── integration_example.py   # NexusTrade integration demo
│   └── quick_reference.py       # Cheat sheet patterns
├── docs/                        # Documentation
│   └── SETUP_GUIDE.md          # Complete setup instructions
├── tests/                       # Pytest test suite
│   ├── __init__.py
│   └── test_client.py          # Client tests
├── pyproject.toml              # Package config (Hatchling)
├── requirements.txt            # Direct dependencies
├── README.md                   # Package overview
└── .gitignore                  # Git ignore rules
```

## Core Components

### 1. Client Classes (src/itl_webull/client.py)

**WebullHistoricalClient**  
- HTTP-based historical market data
- Methods: `get_bars()`, `get_snapshot()`, `get_batch_snapshots()`
- Rate limit: 30 requests/second

**WebullStreamingClient**  
- MQTT-based real-time streaming
- Methods: `subscribe()`, `start_streaming()`, callback handlers
- Latency: ~250ms

**WebullMarketFeed**  
- Unified feed combining historical + streaming
- Methods: `get_analysis_data()`, `multi_symbol_analysis()`
- Built-in technical indicators: SMA 20, SMA 50, spread %, volume avg

### 2. Data Models (src/itl_webull/models.py)

- **QuoteData**: Real-time/snapshot quotes (13 fields)
- **CandleData**: OHLCV bars (9 fields)
- **TickData**: Individual trades (5 fields)

All models use Pydantic for validation.

### 3. Constants (src/itl_webull/constants.py)

- **TimeframeEnum**: M1, M5, M15, M30, H1, H4, D1, W1, MN

## Development Workflow

### Adding New Features

1. **New Client Method**  
   - Add to appropriate class in `client.py`
   - Add unit tests in `test_client.py`
   - Update docstrings
   - Add example to `examples/quick_reference.py`

2. **New Data Model**  
   - Add Pydantic model to `models.py`
   - Export in `__init__.py`
   - Add validation tests in `test_client.py`
   - Update README if public-facing

3. **New Constant/Enum**  
   - Add to `constants.py`
   - Export in `__init__.py`
   - Document in README

### Testing Changes

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=itl_webull --cov-report=html

# Type checking (if mypy added)
mypy src/itl_webull/
```

### Running Examples

```bash
# Set credentials
export WEBULL_APP_KEY="your-key"
export WEBULL_APP_SECRET="your-secret"

# Run integration example
python examples/integration_example.py

# Run quick reference patterns
python examples/quick_reference.py
```

## Code Style Guidelines

### Imports
- Relative imports within package: `from .models import QuoteData`
- Absolute imports in examples: `from itl_webull import WebullMarketFeed`
- Standard library, third-party, local order

### Type Hints
- All public methods have full type hints
- Use `Optional[T]` for nullable returns
- Use `list[T]`, `dict[K, V]` (Python 3.9+ style)

### Docstrings
- Google-style docstrings for all classes and methods
- Args, Returns, Raises sections where applicable
- Usage examples in class docstrings

### Error Handling
- Use `logger.error()` for failures
- Return empty list `[]` or `None` on fetch failures
- Never raise exceptions that crash the client

### Async/Await
- All I/O operations are async (`async def`)
- Use `asyncio.gather()` for parallel requests
- Provide both sync and async streaming methods

## Dependencies

### Core Dependencies (requirements.txt)
```
webull-openapi-python-sdk>=1.0.0  # Webull API client
pydantic>=2.0.0                    # Data validation
```

### Dev Dependencies (pyproject.toml [dev])
```
pytest>=8.0.0
pytest-asyncio>=0.24.0
pytest-cov>=6.0.0
```

## Build & Publish

```bash
# Build package
pip install build
python -m build

# Publish to PyPI
pip install twine
twine upload dist/*

# Publish to TestPyPI
twine upload --repository testpypi dist/*
```

## Environment Variables

```bash
export WEBULL_APP_KEY="your-app-key"
export WEBULL_APP_SECRET="your-app-secret"
export WEBULL_REGION="eu"  # or "us"
```

## Common Tasks

### Add New Timeframe
1. Add to `TimeframeEnum` in `constants.py`
2. Export in `__init__.py`
3. Test in `test_client.py`
4. Document in README

### Add New Indicator
1. Add calculation to `WebullMarketFeed.get_analysis_data()` summary dict
2. Add test in `test_client.py`
3. Document in README and examples

### Add New Subscription Type
1. Add to `WebullStreamingClient.subscribe()` types
2. Add callback handler `on_<type>_message`
3. Add parser method `_handle_<type>`
4. Test streaming in examples
5. Document in README

## Integration Points

### NexusTrade Agents
- Import: `from itl_webull import WebullMarketFeed, TimeframeEnum`
- Use `get_analysis_data()` for complete dataset
- Stream quotes with `WebullStreamingClient`

### External Systems
- JSON export: Use `model.dict()` on any Pydantic model
- Timestamp format: Python `datetime` objects, convert with `.isoformat()`
- Symbol format: US stock symbols (AAPL, TSLA, etc.)

## Troubleshooting

### Common Issues

**Import Error: No module named 'webull'**  
```bash
pip install webull-openapi-python-sdk
```

**401 Unauthorized**  
- Check WEBULL_APP_KEY and WEBULL_APP_SECRET
- Verify credentials at Webull Developer Portal

**No Data Returned**  
- Verify symbol is valid US stock
- Check market hours (pre-market, regular, after-hours)
- Verify subscription includes market data

**MQTT Connection Failed**  
- Check firewall allows MQTT (port 1883)
- Verify session_id is unique
- Check region matches account

## References

- [Webull OpenAPI Docs](https://www.webull.com/openapi)
- [Webull Python SDK](https://github.com/webull-inc/openapi-python-sdk)
- [Pydantic Docs](https://docs.pydantic.dev/)
- [NexusTrade Agents](https://github.com/ITlusions/ITL.Agents)

## LLM/AI Agent Integration

### Webull API Documentation for LLMs

When working with LLM agents (like NexusTrade) that need to understand the Webull API:

**Primary Resources:**
- **LLM Instructions**: https://developer.webull.eu/apis/llms.txt  
  Machine-readable API reference optimized for LLM consumption
  
- **Full API Documentation**: https://developer.webull.eu/apis/docs/  
  Complete human-readable API reference with examples

**Usage Pattern:**

```python
# LLM agents can reference these URLs for real-time API understanding
WEBULL_LLM_INSTRUCTIONS = "https://developer.webull.eu/apis/llms.txt"
WEBULL_API_DOCS = "https://developer.webull.eu/apis/docs/"

# Example: NexusTrade agent fetching API capabilities
async def get_api_capabilities():
    """Fetch current Webull API capabilities for agent planning."""
    async with httpx.AsyncClient() as client:
        response = await client.get(WEBULL_LLM_INSTRUCTIONS)
        return response.text  # LLM-optimized API reference
```

**When to Use:**
- Agent needs to discover available endpoints dynamically
- New Webull features released (agents stay current)
- Debugging API parameter formats or response schemas
- Planning complex multi-endpoint workflows

**Integration with this Library:**

This `itl-webull` package provides a stable Python abstraction over the Webull API. LLM agents should:
1. Use this library for actual API calls (type-safe, tested)
2. Reference the LLM docs URL for understanding capabilities
3. Extend this library when new endpoints are needed

## Status Indicators

✅ **Production-Ready**: Core functionality stable and tested  
✅ **Type-Safe**: Full Pydantic models with validation  
✅ **Async**: Full asyncio/await support  
✅ **Documented**: Complete README, setup guide, examples  
✅ **Tested**: Pytest test suite with mocks  
🔄 **Publishing**: Not yet published to PyPI (pending)  

## Next Steps

1. ✅ Complete package structure migration
2. ✅ Update all imports in examples
3. ✅ Create comprehensive test suite
4. ⏳ Add CI/CD pipeline (GitHub Actions)
5. ⏳ Publish to TestPyPI for validation
6. ⏳ Publish to PyPI for production use
7. ⏳ Integrate with NexusTrade agents

---

**Last Updated**: 2026-08-09  
**Maintainer**: ITL Platform Team
