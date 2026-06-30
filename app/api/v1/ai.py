from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any, Optional
from datetime import datetime, date, timedelta
import uuid

from app.database.db import get_db
from app.models.models import User, Task, CalendarEvent, AILog
from app.schemas import schemas
from app.core import auth_helper
from app.services.gemini_service import ai_service

router = APIRouter(prefix="/ai", tags=["AI Reasoning Core"])

@router.post("/plan", response_model=schemas.AIDailyPlan)
async def generate_plan(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Generate a detailed daily plan: orders tasks and maps out optimized hourly schedule.
    """
    task_query = select(Task).where(
        Task.user_id == current_user.id,
        Task.is_completed == False,
        Task.is_archived == False,
        Task.is_deleted == False
    )
    task_res = await db.execute(task_query)
    tasks = [
        {"id": str(t.id), "title": t.title, "estimated_minutes": t.estimated_minutes, "difficulty": t.difficulty, "priority": t.priority}
        for t in task_res.scalars().all()
    ]
    
    event_query = select(CalendarEvent).where(
        CalendarEvent.user_id == current_user.id,
        CalendarEvent.is_deleted == False
    )
    event_res = await db.execute(event_query)
    events = [
        {"title": e.title, "start_time": e.start_time.strftime("%H:%M"), "end_time": e.end_time.strftime("%H:%M")}
        for e in event_res.scalars().all()
    ]
    
    plan = await ai_service.generate_daily_plan(tasks, events, focus_score=85.0)
    
    # Save log
    ai_log = AILog(
        user_id=current_user.id,
        module="PLANNER",
        raw_prompt=f"Tasks: {len(tasks)}, Events: {len(events)}",
        raw_response=plan.insight
    )
    db.add(ai_log)
    await db.commit()
    return plan

@router.post("/prioritize", response_model=List[schemas.TaskResponse])
async def prioritize_tasks(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Trigger the AI Priority Engine to rearrange and provide recommendation statements.
    """
    task_query = select(Task).where(
        Task.user_id == current_user.id,
        Task.is_completed == False,
        Task.is_deleted == False
    )
    result = await db.execute(task_query)
    tasks = result.scalars().all()
    
    for t in tasks:
        ai_estimate = await ai_service.estimate_task_duration(t.title, t.description or "", t.difficulty)
        t.completion_risk = ai_estimate.missed_deadline_risk
        t.ai_recommendation = ai_estimate.recommendation
        
    await db.commit()
    return tasks

@router.post("/focus")
async def get_focus_coach(
    task_id: Optional[uuid.UUID] = None,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Requests context-aware suggestions from the AI Focus Coach for a task.
    """
    title = "General work focus"
    if task_id:
        query = select(Task).where(Task.id == task_id, Task.user_id == current_user.id)
        res = await db.execute(query)
        task = res.scalars().first()
        if task:
            title = task.title
            
    coaching = await ai_service.generate_focus_coaching(title, focus_score=78.5)
    return {"coaching_advice": coaching}

@router.post("/estimate", response_model=schemas.AITaskEstimate)
async def estimate_task(
    title: str,
    difficulty: str = "MEDIUM",
    description: Optional[str] = None,
    current_user: User = Depends(auth_helper.get_current_user)
):
    """
    Get duration estimate and missed deadline risk for a hypothetical task structure.
    """
    estimate = await ai_service.estimate_task_duration(title, description or "", difficulty)
    return estimate

@router.post("/deadline-risk")
async def analyze_deadline_risk(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Analyzes active task list and returns tasks grouped by deadline risk category.
    """
    query = select(Task).where(
        Task.user_id == current_user.id,
        Task.is_completed == False,
        Task.is_deleted == False
    )
    result = await db.execute(query)
    tasks = result.scalars().all()
    
    high_risk = []
    med_risk = []
    low_risk = []
    
    for t in tasks:
        if t.completion_risk > 0.4:
            high_risk.append(t)
        elif t.completion_risk > 0.15:
            med_risk.append(t)
        else:
            low_risk.append(t)
            
    return {
        "high_risk_tasks": high_risk,
        "medium_risk_tasks": med_risk,
        "low_risk_tasks": low_risk
    }

@router.post("/weekly-plan", response_model=schemas.AIWeeklyPlan)
async def get_weekly_plan(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Generate weekly plan insights.
    """
    query = select(Task).where(
        Task.user_id == current_user.id,
        Task.is_completed == False,
        Task.is_deleted == False
    )
    result = await db.execute(query)
    tasks = [
        {"title": t.title, "difficulty": t.difficulty, "priority": t.priority}
        for t in result.scalars().all()
    ]
    
    plan = await ai_service.generate_weekly_plan(tasks)
    return plan
