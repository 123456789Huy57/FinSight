from __future__ import annotations

import json
import os
import asyncio
import logging
from typing import Any, Dict

import pandas as pd
import requests
import re

from sqlalchemy import select

from db.models import MarketSnapshot, PriceBar
from db.session import AsyncSessionLocal
from providers.factory import get_configured_market_source_id
from services.stock_service import SECTOR_MAP

logger = logging.getLogger("finsight.api")

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


async def _load_price_bars(symbol: str, limit: int = 252) -> list[PriceBar]:
    source = get_configured_market_source_id()
    async with AsyncSessionLocal() as session:
        return list((await session.scalars(
            select(PriceBar).where(PriceBar.symbol == symbol.upper(), PriceBar.source == source)
            .order_by(PriceBar.trade_date.desc()).limit(limit)
        )).all())


async def _load_quote(symbol: str) -> dict[str, Any] | None:
    source = get_configured_market_source_id()
    async with AsyncSessionLocal() as session:
        snapshot = await session.scalar(
            select(MarketSnapshot).where(MarketSnapshot.payload["source"].as_string() == source)
            .order_by(MarketSnapshot.as_of.desc()).limit(1)
        )
        if snapshot is not None:
            item = next((row for row in snapshot.payload.get("items", [])
                         if str(row.get("symbol", "")).upper() == symbol.upper()), None)
            if item is not None and item.get("price") is not None:
                return {
                    "current_price": item["price"], "price_change": item.get("change"),
                    "percent_change": item.get("percentChange"), "volume": item.get("volume"),
                }
        bars = list((await session.scalars(
            select(PriceBar).where(PriceBar.symbol == symbol.upper(), PriceBar.source == source)
            .order_by(PriceBar.trade_date.desc()).limit(2)
        )).all())
    if not bars:
        return None
    latest = bars[0]
    previous = bars[1] if len(bars) > 1 else None
    change = float(latest.close - previous.close) if previous else None
    return {
        "current_price": float(latest.close), "price_change": change,
        "percent_change": change / float(previous.close) * 100 if change is not None and previous.close else None,
        "volume": latest.volume,
    }


async def _technical_snapshot_async(symbol: str) -> Dict[str, Any] | None:
    try:
        bars = await _load_price_bars(symbol)
        bars.reverse()
        history = pd.DataFrame({"close": [float(bar.close) for bar in bars]})
        if history.empty:
            return None

        close_raw = pd.to_numeric(history["close"], errors="coerce").dropna()
        if len(close_raw) < 10:
            return None

        ma20 = close_raw.rolling(20).mean().iloc[-1] if len(close_raw) >= 20 else close_raw.mean()
        ma50 = close_raw.rolling(50).mean().iloc[-1] if len(close_raw) >= 50 else close_raw.mean()
        delta = close_raw.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, pd.NA)
        last_rs = rs.iloc[-1]
        rsi = 100 - (100 / (1 + last_rs)) if pd.notna(last_rs) else None

        last = float(close_raw.iloc[-1])
        prev = float(close_raw.iloc[-2]) if len(close_raw) >= 2 else last
        ret_5d = ((last / float(close_raw.iloc[-6])) - 1) * 100 if len(close_raw) >= 6 else None
        ret_20d = ((last / float(close_raw.iloc[-21])) - 1) * 100 if len(close_raw) >= 21 else None
        trend = "uptrend" if last > ma20 > ma50 else "downtrend" if last < ma20 < ma50 else "sideways"
        return {
            "last_price": round(last, 0),
            "daily_change_pct": round(((last / prev) - 1) * 100, 2) if prev else None,
            "ma20": round(float(ma20), 0) if pd.notna(ma20) else None,
            "ma50": round(float(ma50), 0) if pd.notna(ma50) else None,
            "rsi14": round(float(rsi), 2) if rsi is not None and pd.notna(rsi) else None,
            "ret_5d_pct": round(float(ret_5d), 2) if ret_5d is not None else None,
            "ret_20d_pct": round(float(ret_20d), 2) if ret_20d is not None else None,
            "trend": trend,
        }
    except Exception:
        return None


async def _merge_analysis_context_async(payload: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(payload)
    symbol = str(merged.get("symbol") or "").upper().strip()
    if symbol:
        merged["technical_snapshot"] = await _technical_snapshot_async(symbol)
        merged["sector"] = SECTOR_MAP.get(symbol)
    return merged


def _forecast_snapshot(technical: Dict[str, Any]) -> Dict[str, Any]:
    trend = technical.get("trend")
    daily = technical.get("daily_change_pct")
    ret_5d = technical.get("ret_5d_pct")
    if trend == "uptrend" and (daily is None or daily >= 0):
        return {
            "direction": "Tích cực nhẹ",
            "horizon": "T+1 đến T+5",
            "basis": "Xu hướng tăng và biến động gần nhất chưa phủ định đà giá.",
        }
    if trend == "downtrend" and (daily is None or daily <= 0):
        return {
            "direction": "Tiêu cực nhẹ",
            "horizon": "T+1 đến T+5",
            "basis": "Xu hướng giảm và biến động gần nhất vẫn gây áp lực lên giá.",
        }
    if ret_5d is not None:
        return {
            "direction": "Giằng co",
            "horizon": "T+1 đến T+5",
            "basis": "Tín hiệu ngắn hạn chưa đồng thuận, nên ưu tiên kịch bản dao động.",
        }
    return {
        "direction": "Chưa rõ hướng",
        "horizon": "T+1 đến T+5",
        "basis": "Dữ liệu kỹ thuật chưa đủ để chọn một hướng có ưu thế.",
    }


def _call_gemini(messages: list[dict[str, str]]) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    system = next((message["content"] for message in messages if message["role"] == "system"), None)
    contents = [
        {"role": "model" if message["role"] == "assistant" else "user",
         "parts": [{"text": message["content"]}]}
        for message in messages if message["role"] != "system"
    ]
    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 700,
        },
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    response = requests.post(
        GEMINI_URL.format(model=model),
        params={"key": api_key},
        headers={"Content-Type": "application/json"},
        data=json.dumps(payload),
        timeout=20,
    )
    response.raise_for_status()
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _call_openrouter(messages: list[dict[str, str]]) -> str:
    if os.getenv("GEMINI_API_KEY"):
        return _call_gemini(messages)
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not set")

    model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if referrer := os.getenv("OPENROUTER_SITE_URL"):
        headers["HTTP-Referer"] = referrer
    if title := os.getenv("OPENROUTER_SITE_NAME"):
        headers["X-Title"] = title

    payload = {"model": model, "messages": messages, "temperature": 0.3}
    response = requests.post(OPENROUTER_URL, headers=headers, data=json.dumps(payload), timeout=45)
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def _parse_json_response(content: str) -> Dict[str, Any]:
    """Extract a JSON object from a model response that may include
    markdown code fences or surrounding prose."""
    content = (content or "").strip()
    if content.startswith("```"):
        # ```json ... ``` or ``` ... ```
        inner = content.split("```")
        if len(inner) >= 2:
            content = inner[1]
        if content.lstrip().lower().startswith("json"):
            content = content.lstrip()[4:]
        content = content.strip()
    try:
        parsed = json.loads(content)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        # Last resort: grab the outermost {...} block
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(content[start : end + 1])
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
        return {}


class AIUnavailable(RuntimeError):
    """The model gave no usable answer. The reader is told so; nothing is written in its place."""


MAX_CONTEXT_CHARS = 8_000


def _shorten(value: Any, limit: int = MAX_CONTEXT_CHARS) -> Any:
    """Keep page data as it is, or its first part as text when it is too long to pay for."""
    text = json.dumps(value, ensure_ascii=False, default=str)
    return value if len(text) <= limit else f"{text[:limit]}… (đã cắt bớt)"


async def _ask(system: str, payload: Dict[str, Any]) -> str:
    try:
        content = await asyncio.to_thread(_call_openrouter, [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, default=str)},
        ])
    except Exception as exc:
        # Only the type is logged: provider messages and URLs can carry the key.
        logger.warning("AI model call failed: %s", type(exc).__name__)
        raise AIUnavailable from None
    if not (content or "").strip():
        raise AIUnavailable
    return content


async def explain_async(payload: Dict[str, Any]) -> Dict[str, Any]:
    payload = {key: _shorten(value, MAX_CONTEXT_CHARS // 2) for key, value in payload.items()}
    payload = await _merge_analysis_context_async(payload)
    system = (
        "Bạn là FinSight AI — chuyên gia phân tích tài chính thị trường chứng khoán Việt Nam. "
        "Nhiệm vụ: giải thích ngắn gọn, rõ ràng bằng tiếng Việt cho nhà đầu tư cá nhân. "
        "Phân tích PHẢI bao gồm cả Phân tích kỹ thuật (TA) và Phân tích cơ bản (FA). "
        "KHÔNG đưa khuyến nghị mua/bán/nắm giữ. Hãy đưa một forecast T+1 đến T+5 với hướng "
        "và cơ sở ngắn gọn, không ghi phần trăm hay xác suất. Trả lời ĐÚNG định dạng JSON thuần."
    )
    parsed = _parse_json_response(await _ask(system, payload))
    if not parsed.get("summary"):
        raise AIUnavailable
    parsed.setdefault("forecast", _forecast_snapshot(payload.get("technical_snapshot") or {}))
    return parsed


def generate_market_commentary(market_data: Dict[str, Any]) -> Dict[str, Any]:
    """Generate AI-powered market commentary from real market data."""
    system = (
        "Bạn là FinSight AI — chuyên gia phân tích vĩ mô thị trường chứng khoán Việt Nam. "
        "Dựa vào dữ liệu thị trường được cung cấp, viết nhận định ngắn, trọng tâm bằng tiếng Việt. "
        "KHÔNG đưa khuyến nghị mua/bán. Tập trung vào: diễn biến chỉ số, dòng tiền, ngành dẫn dắt, rủi ro, và số liệu chính. "
        "Trả lời JSON thuần:\n"
        '{\n'
        '  "headline": "1 câu tóm tắt ngắn (10-15 từ)",\n'
        '  "summary": "3-4 câu nhận định súc tích, có số liệu nếu có",\n'
        '  "key_drivers": ["động lực 1 với số liệu", "động lực 2", "động lực 3"],\n'
        '  "bullish_factors": ["điểm tích cực 1", "điểm tích cực 2", "điểm tích cực 3"],\n'
        '  "risk_factors": ["rủi ro 1", "rủi ro 2", "rủi ro 3"],\n'
        '  "watch_next": ["điều cần theo dõi 1", "điều cần theo dõi 2"]\n'
        '}'
    )
    try:
        content = _call_openrouter([
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(market_data, ensure_ascii=False)},
        ])
        parsed = _parse_json_response(content)
        if parsed and "summary" in parsed:
            return parsed
    except Exception:
        pass
    return {}


async def chat_async(question: str, context: Dict[str, Any] | None = None) -> str:
    context = context or {}
    merged = await _merge_analysis_context_async({**context, "question": question})
    data = merged.get("data")
    symbol = str(merged.get("symbol") or (data.get("symbol") if isinstance(data, dict) else "") or "").strip()
    if data is not None:
        merged["data"] = _shorten(data)
    if symbol:
        quote = await _load_quote(symbol)
        if quote:
            merged.setdefault("snapshot", {})
            if quote.get("current_price") is not None:
                merged["snapshot"]["last_price"] = quote["current_price"]
            if quote.get("volume") is not None:
                merged["snapshot"]["volume"] = quote["volume"]
        technical = await _technical_snapshot_async(symbol)
        if technical:
            merged["technical_snapshot"] = {**(merged.get("technical_snapshot") or {}), **technical}

    system = (
        "Bạn là FinSight, chuyên gia phân tích thị trường Việt Nam. "
        "Trả lời bằng tiếng Việt, ngắn gọn, không khuyến nghị mua/bán. "
        "Cuối câu trả lời thêm một câu bắt đầu bằng 'Kết luận:'."
    )
    text = re.sub(r"\s+", " ", (await _ask(system, {"question": question, "context": merged})).strip())
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
    summary_parts = parts[:2]
    match = re.search(r"(?i)(kết luận)[:\-]?\s*(.+?)(?=[.!?]\s|$)", text)
    conclusion = f"Kết luận: {match.group(2).strip() if match else summary_parts[0]}"
    return " ".join(summary_parts + [conclusion])
