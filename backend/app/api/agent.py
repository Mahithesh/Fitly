from fastapi import APIRouter, HTTPException

from app.agent.runner import GeminiNotConfigured, run_agent
from app.api.deps import DbSession, SearchIndex
from app.schemas.agent import ChatRequest, ChatResponse

router = APIRouter(tags=["agent"])


@router.post("/agent/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: DbSession, index: SearchIndex) -> ChatResponse:
    try:
        return run_agent(db, index, payload.message)
    except GeminiNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        if getattr(exc, "code", None) == 429:
            raise HTTPException(
                status_code=429, detail="The assistant has reached its usage limit. Try again in a few minutes."
            ) from exc
        raise HTTPException(status_code=502, detail=f"Gemini request failed: {exc}") from exc
