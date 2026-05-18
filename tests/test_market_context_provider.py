from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.data_sources.market_context import (
    FallbackDemoMarketDataProvider,
    IntelligenceChartProvider,
    MarketDataProvider,
    MarketProviderResult,
    SymbolMarketSnapshot,
    build_intelligence_chart_payload,
    build_intelligence_context_payload,
    build_market_context_payload,
)
from agent_arena.data_sources.intelligence_inputs import ExternalIntelligenceProvider, ExternalIntelligenceResult


class _LiveOkProvider(MarketDataProvider):
    def get_market_data(self) -> MarketProviderResult:
        return MarketProviderResult(
            snapshots=[
                SymbolMarketSnapshot(symbol="BTC", price=70123.45, change_24h_pct=2.5),
                SymbolMarketSnapshot(symbol="ETH", price=3421.12, change_24h_pct=-1.0),
            ],
            source_label="coingecko_public_api",
            provider_timestamp=datetime(2026, 5, 13, 7, 0, 0, tzinfo=UTC),
        )


class _LiveFailProvider(MarketDataProvider):
    def get_market_data(self) -> MarketProviderResult:
        raise TimeoutError("simulated timeout")


class _ChartOkProvider(IntelligenceChartProvider):
    def get_candles(self, symbol: str, timeframe: str):
        assert symbol in {"BTC", "ETH"}
        assert timeframe in {"1H", "4H", "24H"}
        candles = [
            {
                "time": datetime(2026, 5, 13, 7, 0, tzinfo=UTC).isoformat(),
                "open": 100.0,
                "high": 101.0,
                "low": 99.5,
                "close": 100.5,
                "volume": 10.0,
            },
            {
                "time": datetime(2026, 5, 13, 7, 15, tzinfo=UTC).isoformat(),
                "open": 100.5,
                "high": 102.0,
                "low": 100.2,
                "close": 101.7,
                "volume": 15.0,
            },
        ]
        from agent_arena.data_sources.market_context import CandleProviderResult

        return CandleProviderResult(
            candles=candles,
            source_label="binance_public_klines",
            provider_timestamp=datetime(2026, 5, 13, 7, 16, tzinfo=UTC),
            live_available=True,
        )


class _ChartFailProvider(IntelligenceChartProvider):
    def get_candles(self, symbol: str, timeframe: str):
        raise TimeoutError("chart timeout")


class _ExternalStubProvider(ExternalIntelligenceProvider):
    def fetch(self, symbol: str) -> ExternalIntelligenceResult:
        return ExternalIntelligenceResult(
            binance_ticker={
                "status": "live",
                "value": {"last_price": 70100.0, "change_24h_pct": 1.2, "volume": 12345.0},
                "source": "binance_ticker_24hr",
                "live": True,
            },
            funding={
                "status": "live",
                "value": {"funding_rate": 0.0001, "funding_rate_pct": 0.01},
                "source": "bybit_funding_history",
                "live": True,
            },
            open_interest={
                "status": "live",
                "value": {"open_interest": 999999.0, "change_5m_pct": 0.23},
                "source": "bybit_open_interest",
                "live": True,
            },
            macro_context={
                "status": "placeholder",
                "value": "no_external_macro_feed_connected",
                "source": "macro_context_placeholder",
                "live": False,
            },
        )


class _ExternalNoTickerProvider(ExternalIntelligenceProvider):
    def fetch(self, symbol: str) -> ExternalIntelligenceResult:
        return ExternalIntelligenceResult(
            binance_ticker={
                "status": "unavailable",
                "value": None,
                "source": "binance_ticker_24hr",
                "live": False,
                "error": "simulated ticker outage",
            },
            funding={"status": "unavailable", "value": None, "source": "bybit_funding_history", "live": False},
            open_interest={"status": "unavailable", "value": None, "source": "bybit_open_interest", "live": False},
            macro_context={"status": "placeholder", "value": "no_external_macro_feed_connected", "source": "macro_context_placeholder", "live": False},
        )


class _ChartMismatchLiveProvider(IntelligenceChartProvider):
    def get_candles(self, symbol: str, timeframe: str):
        from agent_arena.data_sources.market_context import CandleProviderResult

        candles = [
            {
                "time": datetime(2026, 5, 13, 7, 0, tzinfo=UTC).isoformat(),
                "open": 80000.0,
                "high": 80700.0,
                "low": 79800.0,
                "close": 80200.0,
                "volume": 120.0,
            },
            {
                "time": datetime(2026, 5, 13, 7, 15, tzinfo=UTC).isoformat(),
                "open": 80200.0,
                "high": 81000.0,
                "low": 80100.0,
                "close": 80600.0,
                "volume": 150.0,
            },
        ]
        return CandleProviderResult(
            candles=candles,
            source_label="binance_public_klines",
            provider_timestamp=datetime(2026, 5, 13, 7, 16, tzinfo=UTC),
            live_available=True,
        )


def test_market_context_uses_live_provider_when_available():
    payload = build_market_context_payload(
        live_provider=_LiveOkProvider(),
        fallback_provider=FallbackDemoMarketDataProvider(),
    )

    assert payload["fallback_demo"] is False
    assert payload["source_labels"]["primary"] == "coingecko_public_api"
    assert payload["source_labels"]["live_available"] is True
    assert payload["symbols"]["BTC"]["price"] == 70123.45
    assert payload["symbols"]["ETH"]["change_24h_pct"] == -1.0
    assert payload["live_provider_error"] is None


def test_market_context_falls_back_when_live_provider_fails():
    payload = build_market_context_payload(
        live_provider=_LiveFailProvider(),
        fallback_provider=FallbackDemoMarketDataProvider(),
    )

    assert payload["fallback_demo"] is True
    assert payload["source_labels"]["primary"] == "fallback_demo"
    assert payload["source_labels"]["live_available"] is False
    assert payload["source_labels"]["live_attempted"] is True
    assert payload["symbols"]["BTC"]["price"] == 67250.0
    assert "simulated timeout" in (payload["live_provider_error"] or "")


def test_market_context_supports_fallback_only_mode_without_live_provider():
    payload = build_market_context_payload(
        live_provider=None,
        fallback_provider=FallbackDemoMarketDataProvider(),
    )

    assert payload["fallback_demo"] is True
    assert payload["source_labels"]["primary"] == "fallback_demo"
    assert payload["source_labels"]["live_attempted"] is False
    assert payload["symbols"].keys() >= {"BTC", "ETH"}


def test_intelligence_context_for_btc_contains_agent_context_and_chart():
    payload = build_intelligence_context_payload("BTC", external_provider=_ExternalStubProvider())
    assert payload["symbol"] == "BTC"
    assert payload["pair"] == "BTC/USD"
    assert "agent_context" in payload
    assert payload["agent_context"]["market"] == "BTC/USD"
    assert payload["chart"]["points"]
    assert isinstance(payload["chart_demo"], bool)
    assert isinstance(payload["live_price"], bool)
    assert "quant_signals" in payload
    assert "coinbase_premium" in payload["quant_signals"]
    assert payload["quant_signals"]["coinbase_premium"]["live"] is False
    assert payload["quant_signals"]["binance_ticker"]["status"] == "live"
    assert payload["quant_signals"]["funding_rate"]["status"] == "live"
    assert payload["quant_signals"]["open_interest"]["status"] == "live"
    assert payload["native_data_inputs"]
    assert any(item["name"] == "ohlcv" for item in payload["native_data_inputs"])
    assert payload["agent_context"]["price"] == payload["price"]
    assert payload["quant_signals"]["spot_price"] == payload["price"]
    assert "technical_indicators" in payload
    assert "agent_signal_summary" in payload
    assert "timeframe_intelligence" in payload
    assert "cross_timeframe_alignment" in payload
    assert payload["timeframe_intelligence"].keys() >= {"15m", "1h", "4h"}
    assert payload["technical_indicators"]["rsi_14"]["state"] in {"oversold", "weak", "neutral", "strong", "overbought"}
    assert payload["technical_indicators"]["macd_12_26_9"]["crossover_state"] in {"bullish_cross", "bearish_cross", "neutral"}
    assert payload["technical_indicators"]["ema_trend"]["trend_state"] in {"bullish", "bearish", "compression"}
    assert payload["technical_indicators"]["atr_14"]["atr_state"] in {"calm", "normal", "elevated", "extreme"}
    assert payload["technical_indicators"]["volume_trend"]["volume_state"] in {"declining", "stable", "rising", "spike"}
    assert payload["market_regime_v2"] in {
        "bullish_trend",
        "bearish_trend",
        "range_bound",
        "breakout_building",
        "volatile_reversal",
        "momentum_expansion",
        "compression",
    }
    assert 0.0 <= payload["agent_signal_summary"]["signal_confidence"] <= 1.0
    assert payload["cross_timeframe_alignment"]["alignment_state"] in {
        "bullish_alignment",
        "bearish_alignment",
        "mixed_conditions",
        "reversal_risk",
        "compression_building",
    }
    assert payload["cross_timeframe_alignment"]["conflict_state"] in {"low", "moderate", "high"}
    assert 0.0 <= payload["cross_timeframe_alignment"]["alignment_score"] <= 1.0
    assert payload["agent_signal_summary"]["higher_timeframe_bias"] in {"bullish", "bearish", "neutral"}
    assert payload["agent_signal_summary"]["lower_timeframe_momentum"] in {"accelerating", "decelerating", "stable"}


def test_intelligence_chart_uses_provider_when_available():
    payload = build_intelligence_chart_payload("BTC", "24H", provider=_ChartOkProvider())
    assert payload["symbol"] == "BTC"
    assert payload["timeframe"] == "24H"
    assert payload["source"]["primary"] == "binance_public_klines"
    assert payload["live_candles"] is True
    assert payload["chart_demo"] is False
    assert len(payload["candles"]) == 2
    assert len(payload["line"]) == 2


def test_intelligence_chart_fallback_when_provider_fails():
    payload = build_intelligence_chart_payload("ETH", "4H", provider=_ChartFailProvider())
    assert payload["symbol"] == "ETH"
    assert payload["source"]["primary"] == "fallback_demo_candles"
    assert payload["source"]["fallback_demo"] is True
    assert payload["live_candles"] is False
    assert payload["chart_demo"] is True
    assert len(payload["candles"]) >= 40


def test_intelligence_chart_unsupported_timeframe_raises():
    try:
        build_intelligence_chart_payload("BTC", "2H", provider=_ChartOkProvider())
    except ValueError as exc:
        assert "unsupported timeframe" in str(exc)
    else:
        raise AssertionError("Expected ValueError for unsupported timeframe")


def test_intelligence_context_unsupported_symbol_raises_value_error():
    try:
        build_intelligence_context_payload("SOL")
    except ValueError as exc:
        assert "unsupported symbol" in str(exc)
    else:
        raise AssertionError("Expected ValueError for unsupported symbol")


def test_intelligence_context_prefers_live_chart_price_when_market_context_is_fallback_demo():
    payload = build_intelligence_context_payload(
        "BTC",
        external_provider=_ExternalNoTickerProvider(),
        chart_provider=_ChartMismatchLiveProvider(),
    )
    assert payload["price"] == 80600.0
    assert payload["price_source"] == "binance_live_candle_last_close"
    assert payload["chart_last_close"] == 80600.0
    assert payload["price_consistency_status"] == "mismatch_corrected"
    assert payload["agent_context"]["price"] == 80600.0
    assert payload["quant_signals"]["spot_price"] == 80600.0
