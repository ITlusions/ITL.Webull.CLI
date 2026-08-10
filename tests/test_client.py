"""Basic tests for Webull API clients."""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from itl_webull import (
    WebullHistoricalClient,
    WebullStreamingClient,
    WebullMarketFeed,
    TimeframeEnum,
    QuoteData,
    CandleData,
)


class TestWebullHistoricalClient:
    """Tests for historical data client."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return WebullHistoricalClient("test_key", "test_secret", region="eu")
    
    @pytest.mark.asyncio
    async def test_get_bars_success(self, client):
        """Test successful bar fetch."""
        # Mock the API response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "data": [
                {
                    "t": 1609459200000,  # 2021-01-01 00:00:00
                    "o": 100.0,
                    "h": 101.0,
                    "l": 99.0,
                    "c": 100.5,
                    "v": 1000000,
                    "vwap": 100.25,
                    "n": 1500,
                }
            ]
        }
        
        with patch.object(
            client.data_client.market_data,
            "get_history_bar",
            return_value=mock_response
        ):
            bars = await client.get_bars("AAPL", TimeframeEnum.M1, days=1)
            
            assert len(bars) == 1
            assert bars[0].symbol == "AAPL"
            assert bars[0].timeframe == TimeframeEnum.M1
            assert bars[0].open == 100.0
            assert bars[0].close == 100.5
    
    @pytest.mark.asyncio
    async def test_get_snapshot_success(self, client):
        """Test successful snapshot fetch."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "data": [
                {
                    "t": 1609459200000,
                    "p": 150.0,
                    "bp": 149.95,
                    "ap": 150.05,
                    "bv": 100,
                    "av": 150,
                    "v": 5000000,
                    "lv": 200,
                    "h": 151.0,
                    "l": 149.0,
                    "o": 150.0,
                    "pc": 149.5,
                }
            ]
        }
        
        with patch.object(
            client.data_client.market_data,
            "get_snapshot",
            return_value=mock_response
        ):
            quote = await client.get_snapshot("AAPL")
            
            assert quote is not None
            assert quote.symbol == "AAPL"
            assert quote.price == 150.0
            assert quote.bid == 149.95
            assert quote.ask == 150.05


class TestWebullMarketFeed:
    """Tests for unified market feed."""
    
    @pytest.fixture
    def feed(self):
        """Create test feed."""
        return WebullMarketFeed("test_key", "test_secret", region="eu")
    
    @pytest.mark.asyncio
    async def test_get_analysis_data(self, feed):
        """Test analysis data aggregation."""
        # Mock both bars and snapshot
        mock_bars_response = Mock()
        mock_bars_response.status_code = 200
        mock_bars_response.json.return_value = {
            "data": [
                {"t": i * 60000, "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5, "v": 1000}
                for i in range(60)
            ]
        }
        
        mock_snapshot_response = Mock()
        mock_snapshot_response.status_code = 200
        mock_snapshot_response.json.return_value = {
            "data": [
                {
                    "t": 3600000,
                    "p": 100.75,
                    "bp": 100.70,
                    "ap": 100.80,
                    "bv": 100,
                    "av": 150,
                    "v": 5000000,
                    "lv": 200,
                    "h": 101.0,
                    "l": 99.0,
                    "o": 100.0,
                    "pc": 99.5,
                }
            ]
        }
        
        with patch.object(
            feed.historical.data_client.market_data,
            "get_history_bar",
            return_value=mock_bars_response
        ), patch.object(
            feed.historical.data_client.market_data,
            "get_snapshot",
            return_value=mock_snapshot_response
        ):
            data = await feed.get_analysis_data("AAPL", TimeframeEnum.M5, days=1)
            
            assert "bars" in data
            assert "current_snapshot" in data
            assert "summary" in data
            assert data["summary"]["sma_20"] is not None
            assert data["summary"]["current_price"] == 100.75


class TestModels:
    """Tests for data models."""
    
    def test_quote_data_validation(self):
        """Test QuoteData validation."""
        quote = QuoteData(
            symbol="AAPL",
            timestamp=datetime.now(),
            price=150.0,
            bid=149.95,
            ask=150.05,
            bid_size=100,
            ask_size=150,
            volume=1000000,
            last_volume=200,
            high=151.0,
            low=149.0,
            open=150.0,
            preClose=149.5,
        )
        
        assert quote.symbol == "AAPL"
        assert quote.price == 150.0
        assert quote.bid < quote.ask
    
    def test_candle_data_validation(self):
        """Test CandleData validation."""
        candle = CandleData(
            symbol="TSLA",
            timestamp=datetime.now(),
            timeframe=TimeframeEnum.M1,
            open=200.0,
            high=202.0,
            low=199.0,
            close=201.0,
            volume=500000,
        )
        
        assert candle.symbol == "TSLA"
        assert candle.timeframe == TimeframeEnum.M1
        assert candle.high >= candle.low


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
