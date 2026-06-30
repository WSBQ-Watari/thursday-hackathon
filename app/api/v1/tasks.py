from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, update, and_, or_, desc, asc
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from datetime import datetime
import uuid

from app.database.db import get_db
from app.models.models import User, Task, ActivityLog
from app.schemas import schemas
from app.core import auth_helper
from app.services.gemini_service import ai_service

router = APIRouter(prefix="/tasks", tags=["Tasks"])

@router.get("", response_model=List[schemas.TaskResponse])
async def get_tasks(
    category: Optional[str] = None,
    priority: Optional[str] = None,
    difficulty: Optional[str] = None,
    is_completed: Optional[bool] = None,
    is_archived: bool = False,
    search: Optional[str] = None,
    sort_by: str = "deadline", # deadline, priority, created_at
    sort_order: str = "asc", # asc, desc
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List user tasks with filtering, search, sorting, and pagination.
    """
    query = select(Task).where(
        Task.user_id == current_user.id,
        Task.is_deleted == False,
        Task.is_archived == is_archived
    )
    
    # Filters
    if category:
        query = query.where(Task.category.ilike(category))
    if priority:
        query = query.where(Task.priority == priority.upper())
    if difficulty:
        query = query.where(Task.difficulty == difficulty.upper())
    if is_completed is not None:
        query = query.where(Task.is_completed == is_completed)
    if search:
        query = query.where(
            or_(
                Task.title.ilike(f"%{search}%"),
                Task.description.ilike(f"%{search}%")
            )
        )
        
    # Sorting
    order_col = Task.deadline
    if sort_by == "priority":
        order_col = Task.priority
    elif sort_by == "created_at":
        order_col = Task.created_at
        
    if sort_order == "desc":
        query = query.order_by(desc(order_col))
    else:
        query = query.order_by(asc(order_col))
        
    query = query.offset(skip).limit(limit)
    
    result = await db.execute(query)
    tasks = result.scalars().all()
    return tasks

@router.post("", response_model=schemas.TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    task_in: schemas.TaskCreate,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new task. The system automatically calls Gemini AI to estimate duration,
    assess completion probability, compute deadline risk, and generate recommendations.
    """
    # 1. Ask Gemini to estimate duration & check risk based on task title/desc
    ai_estimate = await ai_service.estimate_task_duration(
        title=task_in.title,
        description=task_in.description or "",
        difficulty=task_in.difficulty
    )
    
    # 2. Build model instance
    task = Task(
        user_id=current_user.id,
        title=task_in.title,
        description=task_in.description,
        deadline=task_in.deadline,
        estimated_minutes=ai_estimate.estimated_minutes or task_in.estimated_minutes,
        priority=task_in.priority.upper(),
        difficulty=task_in.difficulty.upper(),
        energy_required=task_in.energy_required.upper(),
        category=task_in.category,
        tags=task_in.tags or [],
        recurrence_pattern=task_in.recurrence_pattern.upper(),
        completion_risk=ai_estimate.missed_deadline_risk,
        ai_recommendation=ai_estimate.recommendation
    )
    
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    # Log Activity
    log = ActivityLog(
        user_id=current_user.id,
        action="TASK_CREATED",
        details=f"Task '{task.title}' created. AI completion risk evaluated at {int(task.completion_risk * 100)}%."
    )
    db.add(log)
    await db.commit()
    
    return task

@router.patch("/{id}", response_model=schemas.TaskResponse)
async def update_task(
    id: uuid.UUID,
    task_in: schemas.TaskUpdate,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update a task. Re-evaluates risk through Gemini AI if metadata changes.
    """
    query = select(Task).where(
        Task.id == id,
        Task.user_id == current_user.id,
        Task.is_deleted == False
    )
    result = await db.execute(query)
    task = result.scalars().first()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found or not owned by current user"
        )
        
    update_data = task_in.model_dump(exclude_unset=True)
    
    # Handle completion timestamps
    if "is_completed" in update_data:
        if update_data["is_completed"]:
            task.completed_at = datetime.utcnow()
            task.completion_risk = 0.0
            # Track log
            db.add(ActivityLog(user_id=current_user.id, action="TASK_COMPLETED", details=f"Task '{task.title}' completed."))
        else:
            task.completed_at = None

    # Handle archiving timestamps
    if "is_archived" in update_data:
        if update_data["is_archived"]:
            task.archived_at = datetime.utcnow()
        else:
            task.archived_at = None
            
    # Apply standard updates
    for field, value in update_data.items():
        if field not in ["is_completed", "is_archived"]:
            setattr(task, field, value)
            
    # If deadline or difficulty changed, recalculate AI estimates
    if "deadline" in update_data or "difficulty" in update_data or "title" in update_data:
        ai_estimate = await ai_service.estimate_task_duration(
            title=task.title,
            description=task.description or "",
            difficulty=task.difficulty
        )
        task.completion_risk = ai_estimate.missed_deadline_risk
        task.ai_recommendation = ai_estimate.recommendation
        
    await db.commit()
    await db.refresh(task)
    return task

@router.delete("/{id}", response_model=schemas.TaskResponse)
async def delete_task(
    id: uuid.UUID,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Soft delete a task.
    """
    query = select(Task).where(
        Task.id == id,
        Task.user_id == current_user.id,
        Task.is_deleted == False
    )
    result = await db.execute(query)
    task = result.scalars().first()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
        
    task.is_deleted = True
    await db.commit()
    return task

@router.post("/archive", status_code=status.HTTP_200_OK)
async def archive_completed_tasks(
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Move all completed tasks to archive.
    """
    stmt = (
        update(Task)
        .where(
            Task.user_id == current_user.id,
            Task.is_completed == True,
            Task.is_archived == False,
            Task.is_deleted == False
        )
        .values(is_archived=True, archived_at=datetime.utcnow())
    )
    res = await db.execute(stmt)
    await db.commit()
    return {"message": f"Successfully archived tasks."}

@router.post("/{id}/restore", response_model=schemas.TaskResponse)
async def restore_task(
    id: uuid.UUID,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Restore an archived task.
    """
    query = select(Task).where(
        Task.id == id,
        Task.user_id == current_user.id,
        Task.is_deleted == False
    )
    result = await db.execute(query)
    task = result.scalars().first()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
        
    task.is_archived = False
    task.archived_at = None
    await db.commit()
    await db.refresh(task)
    return task
