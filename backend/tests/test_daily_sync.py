import asyncio
import builtins
from pathlib import Path

import pytest
from sqlalchemy import delete, select

import services.news_service as news_service
from db.models import ProviderJobRun
from db.session import AsyncSessionLocal, engine
from scripts import daily_sync

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def recorded(monkeypatch):
    rows = []

    async def record(step, started_at, status, summary, error):
        rows.append((step, status, error))

    monkeypatch.setattr(daily_sync, "_record", record)
    return rows


def _steps(monkeypatch, **outcomes):
    calls = []

    def make(name, outcome):
        async def step():
            calls.append(name)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return step

    monkeypatch.setattr(daily_sync, "STEPS", {name: make(name, value) for name, value in outcomes.items()})
    monkeypatch.setattr(daily_sync, "NEEDS_PROVIDER", set())
    return calls


def test_a_failed_step_does_not_stop_the_next_ones(monkeypatch, recorded):
    calls = _steps(monkeypatch, symbols=OSError("down"), news={"fetched": 3}, history=OSError("down"))
    assert daily_sync.main([]) == 1
    assert calls == ["symbols", "news", "history"]
    assert [(step, status) for step, status, _ in recorded] == [
        ("symbols", "failed"), ("news", "success"), ("history", "failed")]


def test_only_runs_the_requested_steps(monkeypatch, recorded):
    calls = _steps(monkeypatch, symbols={}, news={"fetched": 3}, studies={})
    assert daily_sync.main(["--only", "news"]) == 0
    assert calls == ["news"]


def test_unknown_step_is_rejected():
    with pytest.raises(SystemExit):
        daily_sync.main(["--only", "news,prices"])


def test_news_runs_without_provider_key_or_package(monkeypatch, recorded):
    real_import = builtins.__import__

    def no_vnstock(name, *args, **kwargs):
        if name.split(".")[0] == "vnstock":
            raise ModuleNotFoundError(name)
        return real_import(name, *args, **kwargs)

    async def fake_ingest():
        return {"fetched": 2, "inserted": 1, "tickerLinks": 0}

    monkeypatch.setattr(builtins, "__import__", no_vnstock)
    monkeypatch.setattr(daily_sync.settings, "vnstock_api_key", None)
    monkeypatch.setattr(daily_sync.settings, "market_provider", "vnstock")
    monkeypatch.setattr(daily_sync, "ingest_news", fake_ingest)
    assert daily_sync.main(["--only", "news"]) == 0
    assert daily_sync.main(["--only", "history"]) == 1  # giá thì vẫn đòi đủ khóa và gói


def test_every_feed_down_is_a_failure(monkeypatch, recorded):
    def down(*args, **kwargs):
        raise OSError("feed down")

    monkeypatch.setattr(news_service.requests, "get", down)
    monkeypatch.setattr(news_service, "_FEED_CACHE", None)
    monkeypatch.setattr(daily_sync.settings, "news_feed_enabled", True)
    asyncio.run(engine.dispose())
    assert daily_sync.main(["--only", "news"]) == 1
    assert "No news item was fetched" in recorded[0][2]
    monkeypatch.setattr(news_service, "_FEED_CACHE", None)


@pytest.mark.parametrize("error", [
    RuntimeError("cannot open postgresql+asyncpg://user:secret@db.example/neon now"),
    ConnectionError("password authentication failed for user secret at db.example"),
    ValueError("bad https://key:secret@db.example"),
])
def test_error_text_never_contains_connection_details(error):
    text = daily_sync.describe_error(error)
    assert type(error).__name__ in text
    assert "secret" not in text and "db.example" not in text


def test_result_is_stored_for_each_step(monkeypatch):
    _steps(monkeypatch, news={"fetched": 3})
    marker = "daily-news"

    async def rows(clean=False):
        await engine.dispose()
        async with AsyncSessionLocal.begin() as session:
            found = (await session.scalars(select(ProviderJobRun).where(ProviderJobRun.job_name == marker))).all()
            result = [(row.source, row.status, row.summary) for row in found]
            if clean:
                await session.execute(delete(ProviderJobRun).where(ProviderJobRun.job_name == marker))
        await engine.dispose()
        return result

    before = len(asyncio.run(rows()))
    asyncio.run(daily_sync.run(["news"]))
    after = asyncio.run(rows(clean=True))
    assert len(after) == before + 1
    assert ("rss", "success", {"fetched": 3}) in after


def test_scheduled_workflow_never_installs_the_quarantined_package():
    workflow = (ROOT / ".github/workflows/daily-market-sync.yml").read_text(encoding="utf-8")
    commands = [line for line in workflow.splitlines() if not line.strip().startswith("#")]
    assert not any("vnstock" in line.lower() and "MARKET_PROVIDER" not in line for line in commands)
