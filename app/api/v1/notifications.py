from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from datetime import datetime
import uuid

from app.database.db import get_db
from app.models.models import User, Notification
from app.schemas import schemas
from app.core import auth_helper
from app.services.notification_service import notification_service

router = APIRouter(prefix="/notifications", tags=["Notifications Core"])

@router.get("", response_model=List[schemas.NotificationResponse])
async def get_my_notifications(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Fetch user notification feed.
    """
    query = select(Notification).where(
        Notification.user_id == current_user.id,
        Notification.is_deleted == False
    ).order_by(Notification.sent_at.desc()).limit(20)
    
    result = await db.execute(query)
    notifications = list(result.scalars().all())
    
    # Auto-seed mock alerts if feed is empty
    if not notifications:
        notif1 = Notification(
            user_id=current_user.id,
            title="⏰ Coding Assignment Deadline Near",
            body="Task 'Code Liquid Glass Component Library' is due in 4 hours. You have a high completion delay risk of 45%.",
            type="DEADLINE_RISK"
        )
        notif2 = Notification(
            user_id=current_user.id,
            title="💡 Smart Focus coaching block",
            body="Thursday AI noticed you have a free slots on your schedule from 11:30 AM to 12:30 PM. Let's start focus block now.",
            type="AI_SUGGESTION"
        )
        db.add(notif1)
        db.add(notif2)
        await db.commit()
        await db.refresh(notif1)
        await db.refresh(notif2)
        notifications = [notif1, notif2]
        
    return notifications

@router.post("/test", status_code=status.HTTP_201_CREATED)
async def trigger_test_notification(
    payload: schemas.NotificationTestSend,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Triggers a test notification (simulating FCM dispatch) and registers it in the database.
    """
    # Fetch User settings for token
    fcm_tok = None
    if current_user.settings:
        fcm_tok = current_user.settings.fcm_token
        
    # Dispatch FCM
    if fcm_tok:
        await notification_service.send_push_notification(
            fcm_token=fcm_tok,
            title=payload.title,
            body=payload.body,
            data={"type": payload.type}
        )
        
    # Save to db
    notification = Notification(
        user_id=current_user.id,
        title=payload.title,
        body=payload.body,
        type=payload.type.upper()
    )
    db.add(notification)
    await db.commit()
    await db.refresh(notification)
    
    return {"message": "Test notification registered in feed.", "notification": notification}

@router.patch("/{id}/read", status_code=status.HTTP_200_OK)
async def mark_read(
    id: uuid.UUID,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Mark a notification as read.
    """
    stmt = (
        update(Notification)
        .where(Notification.id == id, Notification.user_id == current_user.id)
        .values(is_read=True)
    )
    await db.execute(stmt)
    await db.commit()
    return {"message": "Notification marked as read."}
