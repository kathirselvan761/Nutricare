import os
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_patient
from app.models import ChatMessage, ChatSession, FeedbackRecord, User
from app.schemas.chatbot_proxy import (
    ChatbotFeedbackRequest,
    ChatbotMessageRequest,
    ChatbotSessionCreateRequest,
    IntegratedCompleteRequest,
)


router = APIRouter(
    prefix="/api/v1/chatbot",
    tags=["Chatbot Proxy"],
)


class ChatbotProxyClient:
    def __init__(
        self,
        *,
        base_url: str,
        service_key: str,
        timeout_seconds: float = 35.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.service_key = service_key
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def _headers(self, user_id: str) -> dict[str, str]:
        return {
            "X-Service-Key": self.service_key,
            "X-User-Id": user_id,
            "Content-Type": "application/json",
        }

    async def _request(self, method: str, path: str, *, user_id: str | None = None, json=None):
        headers = self._headers(user_id) if user_id else {}
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_seconds,
                transport=self.transport,
            ) as client:
                response = await client.request(method, path, headers=headers, json=json)
        except httpx.TimeoutException:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Chatbot service request timed out",
            )
        except httpx.RequestError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Chatbot service is temporarily unreachable",
            )

        if response.status_code in (400, 403, 404, 422):
            try:
                detail = response.json().get(
                    "detail", f"Chatbot service returned HTTP {response.status_code}"
                )
            except Exception:
                detail = f"Chatbot service returned HTTP {response.status_code}"
            raise HTTPException(
                status_code=response.status_code,
                detail=detail,
            )
        if response.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Chatbot service returned HTTP {response.status_code}",
            )
        return response.json()

    async def create_session(self, user_id: str, payload: dict):
        return await self._request(
            "POST",
            "/api/v1/chatbot/sessions",
            user_id=user_id,
            json=payload,
        )

    async def list_sessions(self, user_id: str):
        return await self._request(
            "GET",
            "/api/v1/chatbot/sessions",
            user_id=user_id,
        )

    async def get_session(self, user_id: str, session_id: str):
        return await self._request(
            "GET",
            f"/api/v1/chatbot/sessions/{session_id}",
            user_id=user_id,
        )

    async def send_message(self, user_id: str, session_id: str, payload: dict):
        return await self._request(
            "POST",
            f"/api/v1/chatbot/sessions/{session_id}/messages",
            user_id=user_id,
            json=payload,
        )

    async def delete_session(self, user_id: str, session_id: str):
        return await self._request(
            "DELETE",
            f"/api/v1/chatbot/sessions/{session_id}",
            user_id=user_id,
        )

    async def submit_feedback(self, user_id: str, payload: dict):
        return await self._request(
            "POST",
            "/api/v1/chatbot/feedback",
            user_id=user_id,
            json=payload,
        )

    async def integrated_contracts(self):
        return await self._request(
            "GET",
            "/api/v1/chatbot/integrated/contracts",
        )

    async def integrated_food_actions(self, user_id: str, payload: dict):
        return await self._request(
            "POST",
            "/api/v1/chatbot/integrated/food-actions",
            user_id=user_id,
            json=payload,
        )

    async def integrated_complete(self, user_id: str, payload: dict):
        return await self._request(
            "POST",
            "/api/v1/chatbot/integrated/complete-analysis",
            user_id=user_id,
            json=payload,
        )


def get_chatbot_proxy_client() -> ChatbotProxyClient:
    base_url = os.getenv("CHATBOT_SERVICE_URL", "").strip()
    service_key = os.getenv("CHATBOT_SERVICE_KEY", "").strip()
    if not base_url or not service_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chatbot service is not configured",
        )
    return ChatbotProxyClient(base_url=base_url, service_key=service_key)


def _chat_mirror_available(db: Session) -> bool:
    try:
        inspector = inspect(db.get_bind())
        return (
            inspector.has_table("chat_sessions")
            and inspector.has_table("chat_messages")
        )
    except Exception:
        return False


def _persist_chat_session_mirror(
    db: Session,
    *,
    session_id: str,
    owner_id,
    title: str = "NutriCare Conversation",
    language: str = "auto",
) -> None:
    existing = db.query(ChatSession).filter(ChatSession.session_id == session_id).first()
    now = datetime.now(timezone.utc)
    if existing is None:
        db.add(
            ChatSession(
                session_id=session_id,
                owner_user_id=owner_id,
                title=title[:120],
                language=language[:16],
                is_deleted=False,
                created_at_utc=now,
                updated_at_utc=now,
            )
        )
    else:
        existing.updated_at_utc = now


@router.get("/integrated/contracts")
async def integrated_contracts(
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    return await client.integrated_contracts()


@router.post("/sessions")
async def create_session(
    payload: ChatbotSessionCreateRequest,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    res = await client.create_session(
        str(current_patient.id),
        payload.model_dump(),
    )
    session_id = str(res.get("session_id") or "")
    if session_id:
        if _chat_mirror_available(db):
            _persist_chat_session_mirror(
                db,
                session_id=session_id,
                owner_id=current_patient.id,
                title=str(res.get("title") or payload.title),
                language=str(res.get("language") or payload.language),
            )
            db.commit()
    return res


@router.get("/sessions")
async def list_sessions(
    current_patient: User = Depends(require_patient),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    return await client.list_sessions(str(current_patient.id))


@router.get("/sessions/history")
def list_persisted_chat_history(
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    if not _chat_mirror_available(db):
        return []
    sessions = (
        db.query(ChatSession)
        .filter(
            ChatSession.owner_user_id == current_patient.id,
            ChatSession.is_deleted.is_(False),
        )
        .order_by(ChatSession.updated_at_utc.desc())
        .all()
    )
    out = []
    for sess in sessions:
        messages = (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == sess.session_id)
            .order_by(ChatMessage.created_at_utc.asc())
            .all()
        )
        out.append(
            {
                "session_id": sess.session_id,
                "title": sess.title,
                "language": sess.language,
                "updated_at_utc": sess.updated_at_utc.isoformat() if sess.updated_at_utc else None,
                "message_count": len(messages),
            }
        )
    return out


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    current_patient: User = Depends(require_patient),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    return await client.get_session(str(current_patient.id), session_id)


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: str,
    payload: ChatbotMessageRequest,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    res = await client.send_message(
        str(current_patient.id),
        session_id,
        payload.model_dump(),
    )
    mirror_available = _chat_mirror_available(db)
    if mirror_available:
        _persist_chat_session_mirror(db, session_id=session_id, owner_id=current_patient.id)
    now = datetime.now(timezone.utc)
    user_msg = res.get("user_message")
    assistant_msg = res.get("assistant_message")
    if mirror_available and isinstance(user_msg, dict) and user_msg.get("message_id"):
        if db.query(ChatMessage).filter(ChatMessage.message_id == user_msg["message_id"]).first() is None:
            db.add(
                ChatMessage(
                    message_id=str(user_msg["message_id"]),
                    session_id=session_id,
                    role="user",
                    content=str(user_msg.get("content") or payload.message),
                    detected_language=str(user_msg.get("detected_language") or "english"),
                    intent=str(user_msg.get("intent") or "general_nutrition_hydration"),
                    response_type=str(user_msg.get("response_type") or "user_input"),
                    safety_flagged=bool(user_msg.get("safety_flagged", False)),
                    source_references=[],
                    created_at_utc=now,
                )
            )
    if mirror_available and isinstance(assistant_msg, dict) and assistant_msg.get("message_id"):
        if db.query(ChatMessage).filter(ChatMessage.message_id == assistant_msg["message_id"]).first() is None:
            db.add(
                ChatMessage(
                    message_id=str(assistant_msg["message_id"]),
                    session_id=session_id,
                    role="assistant",
                    content=str(assistant_msg.get("content") or ""),
                    detected_language=str(assistant_msg.get("detected_language") or "english"),
                    intent=str(assistant_msg.get("intent") or "general_nutrition_hydration"),
                    response_type=str(assistant_msg.get("response_type") or "educational_guidance"),
                    safety_flagged=bool(assistant_msg.get("safety_flagged", False)),
                    source_references=assistant_msg.get("citations") or [],
                    created_at_utc=now,
                )
            )
    if mirror_available:
        db.commit()
    return res


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    res = await client.delete_session(str(current_patient.id), session_id)
    existing = (
        db.query(ChatSession)
        .filter(
            ChatSession.session_id == session_id,
            ChatSession.owner_user_id == current_patient.id,
        )
        .first()
    )
    if existing is not None:
        existing.is_deleted = True
        existing.updated_at_utc = datetime.now(timezone.utc)
        db.commit()
    return res


@router.post("/feedback")
async def submit_feedback(
    payload: ChatbotFeedbackRequest,
    current_patient: User = Depends(require_patient),
    db: Session = Depends(get_db),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    res = await client.submit_feedback(
        str(current_patient.id),
        payload.model_dump(),
    )
    fb_id = str(res.get("feedback_id") or f"fb-{uuid.uuid4().hex[:16]}")
    if db.query(FeedbackRecord).filter(FeedbackRecord.feedback_id == fb_id).first() is None:
        valid_rating = (
            payload.rating
            if payload.rating in {"helpful", "not_helpful", "unsafe_concern", "inaccurate_citation"}
            else "helpful"
        )
        sess_exists = (
            payload.session_id
            and db.query(ChatSession).filter(ChatSession.session_id == payload.session_id).first() is not None
        )
        msg_exists = (
            payload.message_id
            and db.query(ChatMessage).filter(ChatMessage.message_id == payload.message_id).first() is not None
        )
        db.add(
            FeedbackRecord(
                feedback_id=fb_id,
                owner_user_id=current_patient.id,
                session_id=payload.session_id if sess_exists else None,
                message_id=payload.message_id if msg_exists else None,
                rating=valid_rating,
                category=payload.category[:64],
                comment=payload.comment[:500],
                created_at_utc=datetime.now(timezone.utc),
            )
        )
        db.commit()
    return res


@router.post("/integrated/food-actions")
async def integrated_food_actions(
    payload: IntegratedCompleteRequest,
    current_patient: User = Depends(require_patient),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    return await client.integrated_food_actions(
        str(current_patient.id),
        {"profile": payload.profile, "food_logs": payload.food_logs},
    )


@router.post("/integrated/complete-analysis")
async def integrated_complete(
    payload: IntegratedCompleteRequest,
    current_patient: User = Depends(require_patient),
    client: ChatbotProxyClient = Depends(get_chatbot_proxy_client),
):
    return await client.integrated_complete(
        str(current_patient.id),
        payload.model_dump(),
    )
