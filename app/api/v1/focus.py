from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import uuid

from app.database.db import get_db
from app.models.models import User, FocusSession, Task, ActivityLog
from app.schemas import schemas
from app.core import auth_helper

router = APIRouter(prefix="/focus", tags=["Focus Session Logger"])

@router.get("", response_model=List[schemas.FocusSessionResponse])
async def get_focus_sessions(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List user focus session history.
    """
    query = select(FocusSession).where(
        FocusSession.user_id == current_user.id,
        FocusSession.is_deleted == False
    ).order_by(FocusSession.created_at.desc())
    result = await db.execute(query)
    sessions = result.scalars().all()
    return sessions

@router.post("", response_model=schemas.FocusSessionResponse, status_code=status.HTTP_201_CREATED)
async def log_focus_session(
    payload: schemas.FocusSessionCreate,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Register completed focus work blocks.
    """
    # Verify task ownership if provided
    if payload.task_id:
        task_query = select(Task).where(Task.id == payload.task_id, Task.user_id == current_user.id)
        task_result = await db.execute(task_query)
        task = task_result.scalars().first()
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked task not found.")
            
        # Update task actual time
        task.actual_minutes += payload.duration_minutes
        
    session = FocusSession(
        user_id=current_user.id,
        task_id=payload.task_id,
        duration_minutes=payload.duration_minutes,
        state=payload.state.upper(),
        notes=payload.notes
    )
    
    db.add(session)
    await db.commit()
    await db.refresh(session)
    
    # Log Activity
    details_str = f"Logged {payload.duration_minutes}m focus session."
    if payload.task_id:
        details_str += f" Linked to task: '{task.title}'."
    db.add(ActivityLog(user_id=current_user.id, action="FOCUS_SESSION_LOGGED", details=details_str))
    await db.commit()
    await db.refresh(session)
    
    return session
