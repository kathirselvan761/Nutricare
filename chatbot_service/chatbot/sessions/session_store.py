"""
NutriCare AI - STEP 20 SQLite Conversation Store (PostgreSQL-Schema Aligned).

Implements parameterized CRUD with strict owner isolation, bounded context windowing,
foreign-key cascades, and configurable TTL expiration. Compatible with the standalone
PostgreSQL schema in `migrations/001_chatbot_tables.sql`.
"""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from chatbot.rag.source_config import BASE_DIR
from chatbot.sessions.session_schemas import (
    ChatMessageRecord,
    ChatSessionDetail,
    ChatSessionInfo,
    RetentionCleanupResult,
)


DEFAULT_DB_PATH = BASE_DIR / "data" / "nutricare_chatbot.sqlite3"
DEFAULT_RETENTION_DAYS = 90


class SessionNotFoundOrForbiddenError(PermissionError):
    """Raised when session does not exist, expired, or belongs to a different owner."""


def resolve_db_path() -> Path:
    env_path = os.getenv("CHATBOT_DB_PATH", "").strip()
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


class SqliteChatSessionStore:
    """Thread-safe parameterized SQLite persistence for chat sessions, messages, and feedback."""

    def __init__(self, db_path: Path | str | None = None, retention_days: int = DEFAULT_RETENTION_DAYS) -> None:
        self.db_path = Path(db_path) if db_path is not None else resolve_db_path()
        self.retention_days = max(1, retention_days)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    session_id TEXT PRIMARY KEY,
                    owner_user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    language TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    expires_at_utc TEXT NOT NULL,
                    is_deleted INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_chat_sessions_owner ON chat_sessions(owner_user_id, is_deleted);

                CREATE TABLE IF NOT EXISTS chat_messages (
                    message_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    detected_language TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    response_type TEXT NOT NULL,
                    safety_flagged INTEGER NOT NULL DEFAULT 0,
                    created_at_utc TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages(session_id, created_at_utc);

                CREATE TABLE IF NOT EXISTS chat_source_references (
                    ref_id TEXT PRIMARY KEY,
                    message_id TEXT NOT NULL REFERENCES chat_messages(message_id) ON DELETE CASCADE,
                    citation_id TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    license_reference TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_feedback (
                    feedback_id TEXT PRIMARY KEY,
                    owner_user_id TEXT NOT NULL,
                    session_id TEXT REFERENCES chat_sessions(session_id) ON DELETE SET NULL,
                    message_id TEXT,
                    rating TEXT NOT NULL,
                    category TEXT NOT NULL,
                    comment TEXT NOT NULL DEFAULT '',
                    created_at_utc TEXT NOT NULL
                );
                """
            )

    def health_check(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT 1").fetchone()
            return bool(row and row[0] == 1)

    def create_session(
        self,
        *,
        owner_user_id: str,
        title: str = "NutriCare Conversation",
        language: str = "auto",
        now_utc: datetime | None = None,
    ) -> ChatSessionInfo:
        now = now_utc or datetime.now(timezone.utc)
        exp = now + timedelta(days=self.retention_days)
        sid = str(uuid.uuid4())
        now_iso = now.isoformat()
        exp_iso = exp.isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_sessions (session_id, owner_user_id, title, language, created_at_utc, updated_at_utc, expires_at_utc, is_deleted)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (sid, owner_user_id, title.strip(), language, now_iso, now_iso, exp_iso),
            )
        return ChatSessionInfo(
            session_id=sid,
            owner_user_id=owner_user_id,
            title=title.strip(),
            language=language,
            created_at_utc=now_iso,
            updated_at_utc=now_iso,
            expires_at_utc=exp_iso,
            message_count=0,
        )

    def list_sessions(self, *, owner_user_id: str, limit: int = 50, offset: int = 0) -> list[ChatSessionInfo]:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.session_id, s.owner_user_id, s.title, s.language, s.created_at_utc, s.updated_at_utc, s.expires_at_utc,
                       COUNT(m.message_id) AS msg_count
                FROM chat_sessions s
                LEFT JOIN chat_messages m ON s.session_id = m.session_id
                WHERE s.owner_user_id = ? AND s.is_deleted = 0 AND s.expires_at_utc > ?
                GROUP BY s.session_id
                ORDER BY s.updated_at_utc DESC
                LIMIT ? OFFSET ?
                """,
                (owner_user_id, now_iso, limit, offset),
            ).fetchall()
        return [
            ChatSessionInfo(
                session_id=r["session_id"],
                owner_user_id=r["owner_user_id"],
                title=r["title"],
                language=r["language"],
                created_at_utc=r["created_at_utc"],
                updated_at_utc=r["updated_at_utc"],
                expires_at_utc=r["expires_at_utc"],
                message_count=int(r["msg_count"]),
            )
            for r in rows
        ]

    def get_session(
        self,
        *,
        session_id: str,
        owner_user_id: str,
        limit_messages: int = 50,
    ) -> ChatSessionDetail:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            srow = conn.execute(
                """
                SELECT session_id, owner_user_id, title, language, created_at_utc, updated_at_utc, expires_at_utc
                FROM chat_sessions
                WHERE session_id = ? AND owner_user_id = ? AND is_deleted = 0 AND expires_at_utc > ?
                """,
                (session_id, owner_user_id, now_iso),
            ).fetchone()
            if srow is None:
                raise SessionNotFoundOrForbiddenError("Session not found or access denied.")

            total_cnt = conn.execute(
                "SELECT COUNT(*) FROM chat_messages WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0]

            mrows = conn.execute(
                """
                SELECT message_id, session_id, role, content, detected_language, intent, response_type, safety_flagged, created_at_utc
                FROM chat_messages
                WHERE session_id = ?
                ORDER BY created_at_utc ASC
                LIMIT ?
                """,
                (session_id, limit_messages),
            ).fetchall()

        info = ChatSessionInfo(
            session_id=srow["session_id"],
            owner_user_id=srow["owner_user_id"],
            title=srow["title"],
            language=srow["language"],
            created_at_utc=srow["created_at_utc"],
            updated_at_utc=srow["updated_at_utc"],
            expires_at_utc=srow["expires_at_utc"],
            message_count=int(total_cnt),
        )
        msgs = tuple(
            ChatMessageRecord(
                message_id=m["message_id"],
                session_id=m["session_id"],
                role=m["role"],
                content=m["content"],
                detected_language=m["detected_language"],
                intent=m["intent"],
                response_type=m["response_type"],
                safety_flagged=bool(m["safety_flagged"]),
                created_at_utc=m["created_at_utc"],
            )
            for m in mrows
        )
        return ChatSessionDetail(session=info, messages=msgs)

    def append_turn(
        self,
        *,
        session_id: str,
        owner_user_id: str,
        user_content: str,
        assistant_content: str,
        detected_language: str,
        intent: str,
        response_type: str,
        safety_flagged: bool,
        now_utc: datetime | None = None,
    ) -> tuple[ChatMessageRecord, ChatMessageRecord]:
        now = now_utc or datetime.now(timezone.utc)
        now_iso = now.isoformat()
        later_iso = (now + timedelta(microseconds=1)).isoformat()
        u_id = str(uuid.uuid4())
        a_id = str(uuid.uuid4())

        with self._connect() as conn:
            srow = conn.execute(
                "SELECT session_id FROM chat_sessions WHERE session_id = ? AND owner_user_id = ? AND is_deleted = 0 AND expires_at_utc > ?",
                (session_id, owner_user_id, now_iso),
            ).fetchone()
            if srow is None:
                raise SessionNotFoundOrForbiddenError("Session not found or access denied.")

            conn.execute(
                """
                INSERT INTO chat_messages (message_id, session_id, role, content, detected_language, intent, response_type, safety_flagged, created_at_utc)
                VALUES (?, ?, 'user', ?, ?, ?, 'user_input', ?, ?)
                """,
                (u_id, session_id, user_content, detected_language, intent, int(safety_flagged), now_iso),
            )
            conn.execute(
                """
                INSERT INTO chat_messages (message_id, session_id, role, content, detected_language, intent, response_type, safety_flagged, created_at_utc)
                VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?)
                """,
                (a_id, session_id, assistant_content, detected_language, intent, response_type, int(safety_flagged), later_iso),
            )
            conn.execute(
                "UPDATE chat_sessions SET updated_at_utc = ? WHERE session_id = ?",
                (later_iso, session_id),
            )

        u_rec = ChatMessageRecord(
            message_id=u_id,
            session_id=session_id,
            role="user",
            content=user_content,
            detected_language=detected_language,
            intent=intent,
            response_type="user_input",
            safety_flagged=safety_flagged,
            created_at_utc=now_iso,
        )
        a_rec = ChatMessageRecord(
            message_id=a_id,
            session_id=session_id,
            role="assistant",
            content=assistant_content,
            detected_language=detected_language,
            intent=intent,
            response_type=response_type,
            safety_flagged=safety_flagged,
            created_at_utc=later_iso,
        )
        return u_rec, a_rec

    def delete_session(self, *, session_id: str, owner_user_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM chat_sessions WHERE session_id = ? AND owner_user_id = ?",
                (session_id, owner_user_id),
            )
            return cur.rowcount > 0

    def cleanup_expired_sessions(self, *, now_utc: datetime | None = None) -> RetentionCleanupResult:
        now = now_utc or datetime.now(timezone.utc)
        cutoff = now.isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM chat_sessions WHERE expires_at_utc <= ? OR is_deleted = 1",
                (cutoff,),
            )
            return RetentionCleanupResult(deleted_sessions=cur.rowcount, cutoff_utc=cutoff)
