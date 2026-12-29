import asyncio
import json
from types import SimpleNamespace

from services import ai_service


def _use_stored_prices(monkeypatch):
    async def bars(_symbol, limit=252):  # newest first, as the query returns them
        return [SimpleNamespace(close=40_000 + index * 100) for index in reversed(range(25))]

    async def quote(_symbol):
        return {"current_price": 42_400, "volume": 123_000}

    monkeypatch.setattr(ai_service, "_load_price_bars", bars)
    monkeypatch.setattr(ai_service, "_load_quote", quote)


def test_technical_snapshot_uses_database_vnd_values(monkeypatch):
    _use_stored_prices(monkeypatch)
    snapshot = asyncio.run(ai_service._technical_snapshot_async("FPT"))

    assert snapshot is not None
    assert snapshot["last_price"] == 42_400
    assert 40_000 < snapshot["ma20"] < 43_000


def test_chat_enriches_from_persisted_data_without_legacy_provider_calls(monkeypatch):
    captured = {}
    _use_stored_prices(monkeypatch)

    def capture(messages):
        captured.update(json.loads(messages[1]["content"]))
        return "Dữ liệu đã được kiểm tra. Kết luận: đây là số liệu quan sát."

    monkeypatch.setattr(ai_service, "_call_openrouter", capture)

    answer = asyncio.run(ai_service.chat_async("Phân tích FPT", context={"symbol": "FPT"}))

    enriched = captured["context"]
    assert enriched["snapshot"] == {"last_price": 42_400, "volume": 123_000}
    assert enriched["technical_snapshot"]["last_price"] == 42_400
    assert "Kết luận:" in answer


def test_scenario_never_carries_a_made_up_probability():
    for technical in ({}, {"trend": "uptrend"}, {"trend": "downtrend"}, {"ret_5d_pct": 1.2}):
        scenario = ai_service._forecast_snapshot(technical)
        assert set(scenario) == {"direction", "horizon", "basis"}
        assert "%" not in scenario["basis"]
