from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_patient
from app.models import (
    DeviceToken,
    Doctor,
    Notification,
    NotificationPreference,
    User,
)
from app.routers.doctor import _get_assigned_patient_or_403
from app.schemas.notification import (
    ROLE_EVENT_TYPES,
    DeviceTokenDeactivateRequest,
    DeviceTokenRegisterRequest,
    DeviceTokenResponse,
    NotificationCreateRequest,
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpsert,
    NotificationResponse,
    UnreadCountResponse,
)
from app.services.fcm_service import send_fcm_notification_to_user

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.post("/device-tokens", response_model=DeviceTokenResponse)
def register_device_token(
    payload: DeviceTokenRegisterRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    existing = (
        db.query(DeviceToken)
        .filter(DeviceToken.fcm_token == payload.fcm_token)
        .first()
    )
    if existing:
        existing.user_id = current_user.id
        existing.platform = payload.platform
        existing.is_active = True
        existing.last_seen_at = now
        token_row = existing
    else:
        token_row = DeviceToken(
            user_id=current_user.id,
            fcm_token=payload.fcm_token,
            platform=payload.platform,
            is_active=True,
            last_seen_at=now,
            created_at=now,
        )
        db.add(token_row)

    db.commit()
    db.refresh(token_row)
    return token_row


@router.delete("/device-tokens")
def deactivate_device_token(
    payload: DeviceTokenDeactivateRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    token_row = (
        db.query(DeviceToken)
        .filter(
            DeviceToken.fcm_token == payload.fcm_token,
            DeviceToken.user_id == current_user.id,
        )
        .first()
    )
    if not token_row:
        raise HTTPException(status_code=404, detail="Device token not found")
    token_row.is_active = False
    db.commit()
    return {"deactivated": True}


@router.get("", response_model=NotificationListResponse)
def list_my_notifications(
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    unread_count = sum(1 for item in items if not item.is_read)
    return NotificationListResponse(notifications=items, unread_count=unread_count)


@router.get("/unread-count", response_model=UnreadCountResponse)
def get_unread_count(
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .count()
    )
    return UnreadCountResponse(unread_count=count)


@router.post(
    "",
    response_model=NotificationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_notification(
    payload: NotificationCreateRequest,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    target_user = current_user
    if payload.target_user_id is not None and payload.target_user_id != current_user.id:
        if current_user.role == "admin":
            target_user = (
                db.query(User).filter(User.id == payload.target_user_id).first()
            )
            if not target_user:
                raise HTTPException(status_code=404, detail="Target user not found")
        elif current_user.role == "doctor":
            doctor = db.query(Doctor).filter(Doctor.user_id == current_user.id).first()
            if not doctor or doctor.verification_status != "approved":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Approved doctor privileges required",
                )
            _, target_user = _get_assigned_patient_or_403(
                doctor, payload.target_user_id, db
            )
            if payload.event_type != "appointment_update":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Doctors may only send appointment_update notifications to assigned patients",
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to create notifications for another user",
            )

    allowed_events = ROLE_EVENT_TYPES.get(target_user.role, frozenset())
    if payload.event_type not in allowed_events:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid event_type '{payload.event_type}' for role '{target_user.role}'",
        )

    item = Notification(
        user_id=target_user.id,
        recipient_role=target_user.role,
        event_type=payload.event_type,
        title=payload.title,
        message=payload.message,
        is_read=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    pref = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == target_user.id)
        .first()
    )
    if pref is None or pref.push_enabled:
        send_fcm_notification_to_user(
            db=db,
            user_id=target_user.id,
            title=item.title,
            body=item.message,
            data={"event_type": item.event_type, "notification_id": str(item.id)},
        )

    return item


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_as_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    item = db.query(Notification).filter(Notification.id == notification_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Notification not found")
    if item.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify another user's notification",
        )
    if not item.is_read:
        item.is_read = True
        item.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(item)
    return item


@router.delete("/{notification_id}")
def delete_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    item = db.query(Notification).filter(Notification.id == notification_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Notification not found")
    if item.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete another user's notification",
        )
    db.delete(item)
    db.commit()
    return {"deleted": True, "id": str(notification_id)}


@router.get("/preferences", response_model=NotificationPreferenceResponse)
def get_notification_preferences(
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    pref = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == current_user.id)
        .first()
    )
    if not pref:
        return NotificationPreferenceResponse(user_id=current_user.id)
    return pref


@router.put("/preferences", response_model=NotificationPreferenceResponse)
def upsert_notification_preferences(
    payload: NotificationPreferenceUpsert,
    current_user: User = Depends(get_current_patient),
    db: Session = Depends(get_db),
):
    pref = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == current_user.id)
        .first()
    )
    now = datetime.now(timezone.utc)
    if pref is None:
        pref = NotificationPreference(
            user_id=current_user.id,
            updated_at=now,
        )
        for field, value in payload.dict(exclude_unset=True).items():
            setattr(pref, field, value)
        db.add(pref)
    else:
        for field, value in payload.dict(exclude_unset=True).items():
            setattr(pref, field, value)
        pref.updated_at = now

    db.commit()
    db.refresh(pref)
    return pref
