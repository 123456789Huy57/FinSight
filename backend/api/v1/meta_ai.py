from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from core.ai_quota import OutOfTurns, person_of, take_turn
from services.ai_service import AIUnavailable, chat_async, explain_async
from services.stock_service import get_data_sources, get_market_status


router = APIRouter(prefix="/api/v1", tags=["v1 meta and ai"])
MAX_QUESTION_CHARS = 1_000


class ExplainRequest(BaseModel):
    type: str
    title: str | None = None
    symbol: str | None = None
    sector: str | None = None
    context: str | None = None
    snapshot: dict | None = None


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    context_type: str | None = None
    context_title: str | None = None
    context_data: Any | None = None


@router.get("/meta")
def data_sources():
    return get_data_sources()


@router.get("/market/status")
def market_status():
    return get_market_status()


async def _answer(request: Request, work) -> Any:
    """Take a turn before any database read or model call, and report a failed model as a failure."""
    try:
        take_turn(person_of(request))
        return await work()
    except OutOfTurns as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from None
    except AIUnavailable:
        raise HTTPException(status_code=503, detail="AI không trả lời. Hãy thử lại sau.") from None


@router.post("/ai/explain")
async def explain_market(body: ExplainRequest, request: Request):
    return await _answer(request, lambda: explain_async(body.model_dump()))


@router.post("/ai/chat")
async def chat_market(body: ChatRequest, request: Request):
    context = {"type": (body.context_type or "")[:200] or None, "title": (body.context_title or "")[:200] or None,
               "data": body.context_data}
    return {"response": await _answer(request, lambda: chat_async(body.question, context=context))}
