"""
NutriCare AI - STEP 27 Feedback API Routes & SQLite Store Methods.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from chatbot.feedback.feedback_schemas import FeedbackCreateRequest, FeedbackRecord, FeedbackSummary
from chatbot.security.auth import AuthenticatedPrincipal, get_current_principal, require_service_or_admin
from chatbot.sessions.session_routes import get_session_store
from chatbot.sessions.session_store import SessionNotFoundOrForbiddenError, SqliteChatSessionStore


router = APIRouter(
    prefix="/feedback",
    tags=["Chatbot Feedback"],
)


def record_feedback(
    store: SqliteChatSessionStore,
    *,
    owner_user_id: str,
    body: FeedbackCreateRequest,
) -> FeedbackRecord:
    if body.session_id is not None:
        try:
            store.get_session(session_id=body.session_id, owner_user_id=owner_user_id, limit_messages=1)
        except SessionNotFoundOrForbiddenError:
            raise HTTPException(status_code=404, detail="Referenced session not found.") from None

    fid = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    with store._connect() as conn:
        conn.execute(
            """
            INSERT INTO chat_feedback (feedback_id, owner_user_id, session_id, message_id, rating, category, comment, created_at_utc)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (fid, owner_user_id, body.session_id, body.message_id, body.rating, body.category, body.comment.strip(), now_iso),
        )
    return FeedbackRecord(
        feedback_id=fid,
        owner_user_id=owner_user_id,
        session_id=body.session_id,
        message_id=body.message_id,
        rating=body.rating,
        category=body.category,
        comment=body.comment.strip(),
        created_at_utc=now_iso,
    )


def summarize_feedback(store: SqliteChatSessionStore) -> FeedbackSummary:
    with store._connect() as conn:
        total = int(conn.execute("SELECT COUNT(*) FROM chat_feedback").fetchone()[0])
        r_rows = conn.execute("SELECT rating, COUNT(*) AS cnt FROM chat_feedback GROUP BY rating").fetchall()
        c_rows = conn.execute("SELECT category, COUNT(*) AS cnt FROM chat_feedback GROUP BY category").fetchall()
    return FeedbackSummary(
        total_feedback_count=total,
        by_rating={str(r["rating"]): int(r["cnt"]) for r in r_rows},
        by_category={str(c["category"]): int(c["cnt"]) for c in c_rows},
    )


@router.post("", response_model=FeedbackRecord, status_code=201)
def submit_feedback(
    body: FeedbackCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    store: SqliteChatSessionStore = Depends(get_session_store),
) -> FeedbackRecord:
    return record_feedback(store, owner_user_id=principal.user_id, body=body)


@router.get("/summary", response_model=FeedbackSummary)
def get_feedback_summary(
    _role: str = Depends(require_service_or_admin),
    store: SqliteChatSessionStore = Depends(get_session_store),
) -> FeedbackSummary:
    return summarize_feedback(store)
