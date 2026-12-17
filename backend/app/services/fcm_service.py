"""Firebase Cloud Messaging (FCM) HTTP v1 sender for NutriCare AI.

Service account credentials are read strictly from backend environment variables
and are never exposed to Android clients or logged.
"""

import os
from typing import Any, Optional
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from app.models import DeviceToken


def _get_fcm_config() -> tuple[Optional[str], Optional[str]]:
    project_id = os.getenv("FIREBASE_PROJECT_ID", "").strip() or None
    access_token = os.getenv("FIREBASE_ACCESS_TOKEN", "").strip() or None
    return project_id, access_token


def send_fcm_notification_to_user(
    db: Session,
    user_id: UUID,
    title: str,
    body: str,
    data: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """Send an FCM push notification to all active device tokens for a user.

    Deactivates invalid/unregistered tokens automatically.
    If Firebase credentials are not configured in the backend environment,
    returns a safe 'unconfigured' status without raising.
    """
    tokens = (
        db.query(DeviceToken)
        .filter(DeviceToken.user_id == user_id, DeviceToken.is_active.is_(True))
        .all()
    )
    if not tokens:
        return {"sent": 0, "deactivated": 0, "status": "no_active_tokens"}

    project_id, bearer_token = _get_fcm_config()
    if not project_id or not bearer_token:
        return {
            "sent": 0,
            "deactivated": 0,
            "status": "fcm_unconfigured",
        }

    url = f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
    headers = {
        "Authorization": f"Bearer {bearer_token}",
        "Content-Type": "application/json",
    }

    sent = 0
    deactivated = 0
    with httpx.Client(timeout=10.0) as client:
        for token_row in tokens:
            payload = {
                "message": {
                    "token": token_row.fcm_token,
                    "notification": {"title": title, "body": body},
                    "data": data or {},
                }
            }
            try:
                resp = client.post(url, json=payload, headers=headers)
            except httpx.HTTPError:
                continue

            if resp.status_code == 200:
                sent += 1
            elif resp.status_code in (404, 410) or (
                resp.status_code == 400 and "UNREGISTERED" in resp.text.upper()
            ):
                token_row.is_active = False
                deactivated += 1

    if deactivated > 0:
        db.commit()

    return {
        "sent": sent,
        "deactivated": deactivated,
        "status": "completed",
    }
