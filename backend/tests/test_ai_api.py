"""AI routes: a failed model must look like a failure, and nobody can spend the key without a limit."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.v1 import meta_ai
from core import ai_quota
from services import ai_service


@pytest.fixture
def ai(monkeypatch):
    """The AI routes alone: no database, no network, a model that answers and records what it got."""
    ai_quota.reset()
    seen: list[dict] = []

    async def no_data(_symbol):
        return None

    def answer(messages):
        seen.append(json.loads(messages[1]["content"]))
        return "Giá giảm ba phiên. Kết luận: cần thêm dữ liệu."

    monkeypatch.setattr(ai_service, "_technical_snapshot_async", no_data)
    monkeypatch.setattr(ai_service, "_load_quote", no_data)
    monkeypatch.setattr(ai_service, "_call_openrouter", answer)
    app = FastAPI()
    app.include_router(meta_ai.router)
    client = TestClient(app)
    client.seen = seen
    yield client
    ai_quota.reset()


def _ask(client, person="1.1.1.1", question="Vì sao HPG giảm?", **body):
    return client.post("/api/v1/ai/chat", json={"question": question, **body}, headers={"X-FinSight-Client": person})


@pytest.mark.parametrize("path, body", [
    ("/api/v1/ai/chat", {"question": "Vì sao thị trường giảm?"}),
    ("/api/v1/ai/explain", {"type": "stock", "symbol": "HPG", "title": "HPG"}),
])
def test_a_failed_model_is_reported_as_a_failure(ai, monkeypatch, path, body):
    def down(_messages):
        raise RuntimeError("model down, key sk-secret")

    monkeypatch.setattr(ai_service, "_call_openrouter", down)
    response = ai.post(path, json=body)
    assert response.status_code == 503
    assert not {"summary", "response", "forecast"} & set(response.json())
    assert "sk-secret" not in response.text


@pytest.mark.parametrize("reply", ["", "không phải JSON", '{"key_drivers": []}'])
def test_an_unusable_explanation_is_a_failure_too(ai, monkeypatch, reply):
    monkeypatch.setattr(ai_service, "_call_openrouter", lambda _messages: reply)
    assert ai.post("/api/v1/ai/explain", json={"type": "news", "title": "Tin"}).status_code == 503


def test_twenty_first_question_in_a_minute_is_refused_for_that_person_only(ai):
    assert {_ask(ai).status_code for _ in range(20)} == {200}
    refused = _ask(ai)
    assert refused.status_code == 429 and "20 lần" in refused.json()["detail"]
    assert _ask(ai, "2.2.2.2").status_code == 200
    assert len(ai.seen) == 21


def test_a_minute_later_the_person_can_ask_again():
    ai_quota.reset()
    start = datetime(2026, 12, 29, 3, 0, tzinfo=timezone.utc)
    for _ in range(20):
        ai_quota.take_turn("1.1.1.1", start)
    with pytest.raises(ai_quota.OutOfTurns):
        ai_quota.take_turn("1.1.1.1", start + timedelta(seconds=59))
    ai_quota.take_turn("1.1.1.1", start + timedelta(seconds=61))


def test_the_whole_site_stops_at_two_hundred_a_day_and_restarts_at_midnight_in_vietnam():
    ai_quota.reset()
    late = datetime(2026, 12, 29, 16, 59, tzinfo=timezone.utc)  # 23:59 in Vietnam
    for index in range(200):
        ai_quota.take_turn(f"10.0.0.{index}", late)
    with pytest.raises(ai_quota.OutOfTurns, match="200"):
        ai_quota.take_turn("9.9.9.9", late)
    ai_quota.take_turn("9.9.9.9", late + timedelta(minutes=2))


def test_a_refused_question_never_reads_the_database(ai, monkeypatch):
    for _ in range(20):
        _ask(ai)

    async def must_not_run(_symbol):
        raise AssertionError("read prices for a refused question")

    monkeypatch.setattr(ai_service, "_load_quote", must_not_run)
    assert _ask(ai, context_data={"symbol": "HPG"}).status_code == 429


def test_long_question_is_invalid_but_long_page_data_is_only_shortened(ai):
    assert _ask(ai, question="x" * 1001).status_code == 422
    assert _ask(ai, question="x" * 1000).status_code == 200
    news = {"items": [{"headline": f"Tin {n}", "summary": "nội dung " * 400} for n in range(5)]}
    assert _ask(ai, context_type="news", context_title="Tin tức", context_data=news).status_code == 200
    sent = json.dumps(ai.seen[-1], ensure_ascii=False)
    assert "Tin 0" in sent and len(sent) < 9_000


@pytest.mark.parametrize("data", [None, [], "chữ", 5, {"symbol": None}])
def test_odd_page_data_does_not_break_the_chat(ai, data):
    assert _ask(ai, context_data=data).status_code == 200
