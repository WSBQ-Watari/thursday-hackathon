from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from datetime import date, datetime
import uuid

from app.database.db import get_db
from app.models.models import User, Habit, ActivityLog
from app.schemas import schemas
from app.core import auth_helper

router = APIRouter(prefix="/habits", tags=["Habits Tracker"])

@router.get("", response_model=List[schemas.HabitResponse])
async def get_habits(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List user habits.
    """
    query = select(Habit).where(
        Habit.user_id == current_user.id,
        Habit.is_deleted == False
    ).order_by(Habit.created_at.desc())
    
    result = await db.execute(query)
    habits = result.scalars().all()
    return habits

@router.post("", response_model=schemas.HabitResponse, status_code=status.HTTP_201_CREATED)
async def create_habit(
    habit_in: schemas.HabitCreate,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new habit to track.
    """
    habit = Habit(
        user_id=current_user.id,
        title=habit_in.title,
        description=habit_in.description,
        frequency=habit_in.frequency.upper()
    )
    db.add(habit)
    await db.commit()
    await db.refresh(habit)
    
    db.add(ActivityLog(user_id=current_user.id, action="HABIT_CREATED", details=f"Habit '{habit.title}' added."))
    await db.commit()
    await db.refresh(habit)
    
    return habit

@router.post("/{id}/complete", response_model=schemas.HabitResponse)
async def complete_habit(
    id: uuid.UUID,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Mark habit completed for today and increment streak counters.
    """
    query = select(Habit).where(
        Habit.id == id,
        Habit.user_id == current_user.id,
        Habit.is_deleted == False
    )
    result = await db.execute(query)
    habit = result.scalars().first()
    
    if not habit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Habit not found"
        )
        
    today = date.today()
    if habit.last_completed == today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Habit already completed today."
        )
        
    # Check if last completion was yesterday to maintain streak
    yesterday = today - timedelta(days=1) if hasattr(habit, "last_completed") else None
    if habit.last_completed == yesterday:
        habit.streak += 1
    elif habit.last_completed is None or (today - habit.last_completed).days > 1:
        habit.streak = 1
        
    if habit.streak > habit.best_streak:
        habit.best_streak = habit.streak
        
    habit.last_completed = today
    await db.commit()
    await db.refresh(habit)
    
    # Log Activity
    db.add(ActivityLog(user_id=current_user.id, action="HABIT_COMPLETED", details=f"Habit '{habit.title}' completed today. Streak is now {habit.streak} days."))
    await db.commit()
    await db.refresh(habit)
    
    return habit
