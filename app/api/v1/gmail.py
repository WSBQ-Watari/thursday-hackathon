from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from datetime import datetime
import uuid

from app.database.db import get_db
from app.models.models import User, EmailTask, Task, ActivityLog
from app.schemas import schemas
from app.core import auth_helper
from app.services.google_service import gmail_service
from app.services.gemini_service import ai_service

router = APIRouter(prefix="/gmail", tags=["Gmail Sync"])

@router.post("/connect")
async def connect_gmail(current_user: User = Depends(auth_helper.get_current_user)):
    """
    Connect Gmail OAuth credentials.
    """
    return {"message": "Gmail account connection simulated successfully."}

@router.post("/sync", response_model=List[schemas.EmailTaskResponse])
async def sync_emails(
    request: schemas.EmailSyncRequest,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Download mock emails and parse them via Gemini to identify pending tasks.
    Saved to EmailTasks table.
    """
    # Fetch mock messages
    messages = await gmail_service.get_messages(current_user.id, max_results=request.max_results)
    
    synced_email_tasks = []
    for msg in messages:
        # Check if email is already synced
        query = select(EmailTask).where(
            EmailTask.user_id == current_user.id,
            EmailTask.email_id == msg["id"],
            EmailTask.is_deleted == False
        )
        result = await db.execute(query)
        existing = result.scalars().first()
        
        if not existing:
            # Parse with AI to identify if tasks exist
            ai_extraction = await ai_service.extract_tasks_from_email(
                subject=msg["subject"],
                sender=msg["sender"],
                snippet=msg["snippet"]
            )
            
            # Save EmailTask log
            email_task = EmailTask(
                user_id=current_user.id,
                email_id=msg["id"],
                subject=msg["subject"],
                sender=msg["sender"],
                snippet=msg["snippet"],
                status="PENDING"
            )
            db.add(email_task)
            await db.commit()
            await db.refresh(email_task)
            synced_email_tasks.append(email_task)
        else:
            synced_email_tasks.append(existing)
            
    return synced_email_tasks

@router.post("/extract/{id}", response_model=schemas.TaskResponse)
async def extract_task_from_email(
    id: uuid.UUID,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Converts a parsed EmailTask into an active task in the user's workspace.
    """
    query = select(EmailTask).where(
        EmailTask.id == id,
        EmailTask.user_id == current_user.id,
        EmailTask.is_deleted == False
    )
    result = await db.execute(query)
    email_task = result.scalars().first()
    
    if not email_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Email task log not found"
        )
        
    if email_task.status == "CONVERTED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email has already been converted to a task."
        )
        
    # Trigger AI Extraction helper
    ai_extraction = await ai_service.extract_tasks_from_email(
        subject=email_task.subject or "",
        sender=email_task.sender or "",
        snippet=email_task.snippet or ""
    )
    
    extracted = ai_extraction.extracted_tasks[0] if ai_extraction.extracted_tasks else None
    if not extracted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="AI failed to extract any tasks from this email text."
        )
        
    deadline_val = None
    if extracted.deadline:
        try:
            deadline_val = datetime.fromisoformat(extracted.deadline)
        except ValueError:
            deadline_val = datetime.utcnow() + timedelta(days=2)
            
    # Estimate time & risk
    duration_res = await ai_service.estimate_task_duration(
        title=extracted.title,
        description=extracted.description or "",
        difficulty=extracted.difficulty
    )
    
    new_task = Task(
        user_id=current_user.id,
        title=extracted.title,
        description=extracted.description or f"Extracted from email: '{email_task.subject}' by {email_task.sender}",
        deadline=deadline_val,
        estimated_minutes=duration_res.estimated_minutes,
        priority=extracted.priority.upper(),
        difficulty=extracted.difficulty.upper(),
        completion_risk=duration_res.missed_deadline_risk,
        ai_recommendation=duration_res.recommendation
    )
    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)
    
    # Update EmailTask
    email_task.status = "CONVERTED"
    email_task.extracted_task_id = new_task.id
    
    # Log Activity
    db.add(ActivityLog(
        user_id=current_user.id,
        action="TASK_EXTRACTED_FROM_EMAIL",
        details=f"Task '{new_task.title}' extracted from email ID {email_task.email_id}."
    ))
    await db.commit()
    await db.refresh(new_task)
    
    return new_task
