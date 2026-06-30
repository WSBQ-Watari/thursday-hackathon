from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from app.database.db import get_db
from app.models.models import User, Settings, ActivityLog
from app.schemas import schemas
from app.core import auth_helper

router = APIRouter(prefix="/settings", tags=["User Preferences"])

@router.get("", response_model=schemas.SettingsResponse)
async def get_settings(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Fetch current user preferences.
    """
    query = select(Settings).where(
        Settings.user_id == current_user.id,
        Settings.is_deleted == False
    )
    result = await db.execute(query)
    user_settings = result.scalars().first()
    
    # Auto-seed settings if missing
    if not user_settings:
        user_settings = Settings(user_id=current_user.id)
        db.add(user_settings)
        await db.commit()
        await db.refresh(user_settings)
        
    return user_settings

@router.patch("", response_model=schemas.SettingsResponse)
async def update_settings(
    settings_in: schemas.SettingsUpdate,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Modify user settings values.
    """
    query = select(Settings).where(
        Settings.user_id == current_user.id,
        Settings.is_deleted == False
    )
    result = await db.execute(query)
    user_settings = result.scalars().first()
    
    if not user_settings:
        user_settings = Settings(user_id=current_user.id)
        db.add(user_settings)
        
    update_data = settings_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user_settings, field, value)
        
    await db.commit()
    await db.refresh(user_settings)
    
    # Log Activity
    db.add(ActivityLog(user_id=current_user.id, action="SETTINGS_UPDATED", details="User modified settings details."))
    await db.commit()
    await db.refresh(user_settings)
    
    return user_settings
