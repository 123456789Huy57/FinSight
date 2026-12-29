"""What the news API returns for stored articles, read through the real route."""

import asyncio
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import delete

from core.config import settings
from db.models import NewsArticle, NewsSymbol, Symbol
from db.session import AsyncSessionLocal, engine


@pytest.fixture
def stored_news(client, seed_symbols, monkeypatch):
    """Store articles with links, return them as the API shows them, then remove them."""
    monkeypatch.setattr(settings, "news_feed_enabled", True)
    ids: list[str] = []

    def run(work) -> None:
        async def inside() -> None:
            await engine.dispose()
            async with AsyncSessionLocal.begin() as session:
                await work(session)
            await engine.dispose()
        asyncio.run(inside())

    def store(title: str, *symbols: tuple[str, str]) -> dict:
        seed_symbols(*[Symbol(symbol=code, name=name, exchange="HOSE", is_active=True) for code, name in symbols])
        article_id = str(uuid.uuid4())
        ids.append(article_id)

        async def insert(session) -> None:
            session.add(NewsArticle(id=article_id, url=f"https://example.test/{article_id}", source="Test", title=title,
                                    summary="", published_at=datetime(2099, 1, 1, tzinfo=timezone.utc), raw_hash=uuid.uuid4().hex))
            await session.flush()
            session.add_all([NewsSymbol(article_id=article_id, symbol=code) for code, _ in symbols])
        run(insert)
        items = client.get("/api/v1/news", params={"limit": 5}).json()["items"]
        return next(item for item in items if item["id"] == article_id)

    yield store
    run(lambda session: session.execute(delete(NewsArticle).where(NewsArticle.id.in_(ids))))


def test_news_carries_no_prewritten_impact_text(stored_news):
    item = stored_news("Hòa Phát báo lãi quý cao nhất trong 5 năm", ("HPG", "Tập đoàn Hòa Phát"))
    assert item["relatedSymbols"] == ["HPG"]
    assert not [key for key in item if "impact" in key.lower()]
    assert item["reactions"][0]["t1"]["status"] == "pending"


def test_a_stored_link_that_no_longer_has_a_reason_is_not_shown(stored_news, client):
    hcm = ("HCM", "Công ty Cổ phần Chứng khoán Thành phố Hồ Chí Minh")
    wrong = stored_news("TP HCM đề xuất chi 3.000 tỷ đồng làm đường", hcm)
    right = stored_news("Cổ phiếu HCM tăng trần", hcm)
    assert (wrong["relatedSymbols"], wrong["linkEvidence"], wrong["reactions"]) == ([], [], [])
    assert right["relatedSymbols"] == ["HCM"]
    listed = client.get("/api/v1/news", params={"symbol": "HCM"}).json()
    ids = {item["id"] for item in listed["items"]}
    assert right["id"] in ids and wrong["id"] not in ids
    assert listed["total"] == len(listed["items"])
