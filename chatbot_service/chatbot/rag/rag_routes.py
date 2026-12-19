"""
NutriCare AI - STEP 12.13 Secured Research-Only RAG FastAPI Router.

Disabled by default unless `CHATBOT_RESEARCH_ENABLED=true` and valid >=32 char
`CHATBOT_RESEARCH_ACCESS_TOKEN` is presented via `X-Research-Token`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException

from chatbot.ml_research_config import ResearchAccessConfig
from chatbot.ml_research_security import (
    ResearchAccessControl,
    ResearchAccessDisabledError,
    ResearchAuthenticationError,
)
from chatbot.rag.rag_schemas import RagChatRequest, RagChatResponse
from chatbot.rag.rag_service import ResearchRagService


router = APIRouter(
    prefix="/research/rag",
    tags=["Research RAG Prototype"],
)

_default_rag_service: ResearchRagService | None = None


def get_rag_service() -> ResearchRagService:
    global _default_rag_service
    if _default_rag_service is None:
        _default_rag_service = ResearchRagService()
    return _default_rag_service


def get_research_access_config() -> ResearchAccessConfig:
    return ResearchAccessConfig.from_environment()


def require_research_rag_access(
    x_research_token: str | None = Header(default=None, alias="X-Research-Token"),
    cfg: ResearchAccessConfig = Depends(get_research_access_config),
) -> bool:
    """Fail closed if research mode is disabled or token fails validation."""
    ctl = ResearchAccessControl(config=cfg)
    try:
        return ctl.authorize(x_research_token)
    except ResearchAccessDisabledError:
        raise HTTPException(
            status_code=403,
            detail="Research RAG access is disabled by default.",
        ) from None
    except ResearchAuthenticationError:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized research access token.",
        ) from None


@router.get("/status")
def rag_status(
    _authorized: bool = Depends(require_research_rag_access),
    service: ResearchRagService = Depends(get_rag_service),
) -> dict:
    return service.get_governance_status()


@router.post("/query", response_model=RagChatResponse)
def rag_query(
    request: RagChatRequest,
    _authorized: bool = Depends(require_research_rag_access),
    service: ResearchRagService = Depends(get_rag_service),
) -> RagChatResponse:
    return service.answer_query(request)
