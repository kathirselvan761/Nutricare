from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_patient
from app.models import Notification, NotificationPreference, User
from app.schemas import (
    NotificationCreate,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)

router = APIRouter(
    prefix="/api/notifications",
    tags=["Notifications"],
)

DEFAULT_LOCK_SCREEN_SUMMARIES = {
    "MEAL_REMINDER": "NutriCare reminder: scheduled meal check-in.",
    "WATER_REMINDER": "NutriCare reminder: hydration check-in.",
    "FOOD_LOG_REMINDER": "NutriCare reminder: log your meals today.",
    "FOLLOW_UP_REMINDER": "NutriCare reminder: follow-up check-in.",
    "DOCTOR_REVIEW_DECISION": "You have a clinician review status update in NutriCare.",
    "REVIEW_MODIFICATION_REQUEST": "Clinician feedback is ready for review inside NutriCare.",
    "DIETARY_MONITORING_SUMMARY": "Your daily NutriCare monitoring summary is ready.",
}


def get_or_create_preferences(user_id: UUID, db: Session) -> NotificationPreference:
    prefs = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == user_id)
        .first()
    )
    if prefs is None:
        prefs = NotificationPreference(
            user_id=user_id,
            meal_reminders_enabled=True,
            water_reminders_enabled=True,
            food_log_reminders_enabled=True,
            doctor_updates_enabled=True,
        )
        db.add(prefs)
        db.flush()
    return prefs


def create_user_notification(
    db: Session,
    *,
    user_id: UUID,
    notification_type: str,
    title: str,
    message: str,
    lock_screen_safe_summary: str | None = None,
    dedup_key: str | None = None,
    scheduled_for: datetime | None = None,
) -> Notification:
    if dedup_key:
        existing = (
            db.query(Notification)
            .filter(
                Notification.user_id == user_id,
                Notification.dedup_key == dedup_key,
                Notification.is_cancelled.is_(False),
            )
            .first()
        )
        if existing is not None:
            return existing

    safe_summary = (
        lock_screen_safe_summary.strip()
        if lock_screen_safe_summary and lock_screen_safe_summary.strip()
        else DEFAULT_LOCK_SCREEN_SUMMARIES.get(
            notification_type, "You have a new NutriCare update."
        )
    )
    row = Notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title.strip(),
        message=message.strip(),
        lock_screen_safe_summary=safe_summary[:160],
        dedup_key=dedup_key,
        is_read=False,
        is_cancelled=False,
        scheduled_for=scheduled_for,
    )
    db.add(row)
    db.flush()
    return row


@router.get("", response_model=list[NotificationResponse])
def list_my_notifications(
    include_cancelled: bool = Query(default=False),
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    try:
        with db.begin_nested():
            query = db.query(Notification).filter(Notification.user_id == current_user.id)
            if not include_cancelled:
                query = query.filter(Notification.is_cancelled.is_(False))
            return query.order_by(Notification.created_at.desc()).all()
    except Exception:
        return []


@router.post("", response_model=NotificationResponse)
def create_my_notification(
    payload: NotificationCreate,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    prefs = get_or_create_preferences(current_user.id, db)
    pref_blocked = (
        (payload.notification_type == "MEAL_REMINDER" and not prefs.meal_reminders_enabled)
        or (payload.notification_type == "WATER_REMINDER" and not prefs.water_reminders_enabled)
        or (payload.notification_type == "FOOD_LOG_REMINDER" and not prefs.food_log_reminders_enabled)
    )
    if pref_blocked:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Notification type {payload.notification_type} is disabled in user preferences",
        )

    item = create_user_notification(
        db,
        user_id=current_user.id,
        notification_type=payload.notification_type,
        title=payload.title,
        message=payload.message,
        lock_screen_safe_summary=payload.lock_screen_safe_summary,
        dedup_key=payload.dedup_key,
        scheduled_for=payload.scheduled_for,
    )
    db.commit()
    db.refresh(item)
    return item


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    item = db.query(Notification).filter(Notification.id == notification_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    if item.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to access this notification")
    if item.is_cancelled:
        raise HTTPException(status_code=400, detail="Notification has been cancelled")
    item.is_read = True
    item.read_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{notification_id}", response_model=NotificationResponse)
def cancel_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    item = db.query(Notification).filter(Notification.id == notification_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    if item.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this notification")
    item.is_cancelled = True
    db.commit()
    db.refresh(item)
    return item


@router.get("/preferences", response_model=NotificationPreferenceResponse)
def get_notification_preferences(
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    try:
        with db.begin_nested():
            prefs = get_or_create_preferences(current_user.id, db)
            db.commit()
            db.refresh(prefs)
            return prefs
    except Exception:
        db.rollback()
        return NotificationPreferenceResponse(
            id=current_user.id,
            user_id=current_user.id,
            meal_reminders_enabled=True,
            water_reminders_enabled=True,
            food_log_reminders_enabled=True,
            doctor_updates_enabled=True,
            quiet_hours_start=None,
            quiet_hours_end=None,
            updated_at=datetime.now(timezone.utc),
        )


@router.put("/preferences", response_model=NotificationPreferenceResponse)
def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    prefs = get_or_create_preferences(current_user.id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(prefs, field, value)
    prefs.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(prefs)
    return prefs
