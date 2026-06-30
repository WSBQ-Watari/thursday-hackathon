from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from datetime import datetime, date, timedelta

from app.database.db import get_db
from app.models.models import User, CalendarEvent, Schedule, Task
from app.schemas import schemas
from app.core import auth_helper
from app.services.google_service import calendar_service
from app.services.gemini_service import ai_service

router = APIRouter(prefix="/calendar", tags=["Calendar"])

@router.get("", response_model=List[schemas.CalendarEventResponse])
async def get_calendar_events(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Fetch all active calendar events synced for the user.
    """
    query = select(CalendarEvent).where(
        CalendarEvent.user_id == current_user.id,
        CalendarEvent.is_deleted == False
    ).order_by(CalendarEvent.start_time.asc())
    
    result = await db.execute(query)
    events = result.scalars().all()
    return events

@router.post("/sync", status_code=status.HTTP_200_OK)
async def sync_calendar(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Simulate OAuth sync with Google Calendar. Retrieves calendar events,
    populates database, and flags overlaps.
    """
    # Fetch events from external mock
    start_time = datetime.utcnow() - timedelta(days=1)
    end_time = datetime.utcnow() + timedelta(days=7)
    
    external_events = await calendar_service.get_events(current_user.id, start_time, end_time)
    
    synced_count = 0
    for evt in external_events:
        # Check if already exists in DB
        query = select(CalendarEvent).where(
            CalendarEvent.user_id == current_user.id,
            CalendarEvent.external_event_id == evt["external_event_id"],
            CalendarEvent.is_deleted == False
        )
        result = await db.execute(query)
        existing = result.scalars().first()
        
        if not existing:
            new_evt = CalendarEvent(
                user_id=current_user.id,
                external_event_id=evt["external_event_id"],
                title=evt["title"],
                description=evt["description"],
                start_time=evt["start_time"],
                end_time=evt["end_time"],
                location=evt["location"],
                status=evt["status"],
                is_all_day=evt["is_all_day"]
            )
            db.add(new_evt)
            synced_count += 1
            
    await db.commit()
    return {"message": f"Successfully synced calendar. Added {synced_count} new events."}

@router.post("/rebuild", response_model=List[schemas.ScheduleResponse])
async def rebuild_schedule(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    AI-driven schedule reconstruction. Clears current schedules and asks Gemini
    to build an optimized daily agenda slotting tasks around calendar events.
    """
    today = date.today()
    
    # 1. Fetch user tasks that are not completed and not archived
    task_query = select(Task).where(
        Task.user_id == current_user.id,
        Task.is_completed == False,
        Task.is_archived == False,
        Task.is_deleted == False
    )
    task_result = await db.execute(task_query)
    tasks = task_result.scalars().all()
    
    # Convert tasks to simple structures for prompt
    task_list = [
        {
            "id": str(t.id),
            "title": t.title,
            "estimated_minutes": t.estimated_minutes,
            "difficulty": t.difficulty,
            "priority": t.priority,
            "deadline": t.deadline.isoformat() if t.deadline else None
        }
        for t in tasks
    ]
    
    # 2. Fetch user calendar events for today
    start_of_today = datetime.combine(today, datetime.min.time())
    end_of_today = datetime.combine(today, datetime.max.time())
    event_query = select(CalendarEvent).where(
        CalendarEvent.user_id == current_user.id,
        CalendarEvent.start_time >= start_of_today,
        CalendarEvent.start_time <= end_of_today,
        CalendarEvent.is_deleted == False
    )
    event_result = await db.execute(event_query)
    events = event_result.scalars().all()
    
    event_list = [
        {
            "title": e.title,
            "start_time": e.start_time.strftime("%H:%M"),
            "end_time": e.end_time.strftime("%H:%M")
        }
        for e in events
    ]
    
    # 3. Request daily schedule optimization from Gemini Planner service
    ai_plan = await ai_service.generate_daily_plan(task_list, event_list, focus_score=85.0)
    
    # 4. Clear current unsaved schedules for today
    delete_stmt = delete(Schedule).where(
        Schedule.user_id == current_user.id,
        Schedule.date == today,
        Schedule.is_locked == False
    )
    await db.execute(delete_stmt)
    
    # 5. Insert new schedule blocks
    new_schedules = []
    for item in ai_plan.hourly_schedule:
        try:
            start_dt = datetime.combine(today, datetime.strptime(item.start_time, "%H:%M").time())
            end_dt = datetime.combine(today, datetime.strptime(item.end_time, "%H:%M").time())
        except ValueError:
            # Fallback if AI produces weird formatted time
            start_dt = start_of_today + timedelta(hours=9)
            end_dt = start_dt + timedelta(minutes=30)
            
        task_id_uuid = None
        if item.task_id:
            try:
                task_id_uuid = uuid.UUID(item.task_id)
            except ValueError:
                task_id_uuid = None

        new_schedule = Schedule(
            user_id=current_user.id,
            task_id=task_id_uuid,
            date=today,
            start_time=start_dt,
            end_time=end_dt,
            title=item.title,
            category=item.category.upper(),
            is_locked=False
        )
        db.add(new_schedule)
        new_schedules.append(new_schedule)
        
    await db.commit()
    
    # Trigger refresh
    for s in new_schedules:
        await db.refresh(s)
        
    return new_schedules
