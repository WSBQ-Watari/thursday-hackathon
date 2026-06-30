from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta
import uuid

from app.database.db import get_db
from app.models.models import User, Task, FocusSession, VoiceHistory, ActivityLog
from app.schemas import schemas
from app.core import auth_helper
from app.services.gemini_service import ai_service

router = APIRouter(prefix="/voice", tags=["Voice Recognition & Executive Execution"])

@router.post("", response_model=schemas.VoiceResponse)
async def process_voice_command(
    req: schemas.VoiceRequest,
    current_user: User = Depends(auth_helper.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Process speech transcripts, detect intent with Gemini, execute actions directly,
    and return synthetic text outputs for voice synthesizers.
    """
    # 1. Feed transcript text to Gemini intent detector
    ai_intent = await ai_service.detect_voice_intent(req.speech_text)
    
    executed_details = None
    
    # 2. Execute target action on the database
    if ai_intent.intent == "CREATE_TASK":
        title = ai_intent.parameters.get("title", "New voice task")
        # Ask Gemini to estimate duration & check risk
        ai_estimate = await ai_service.estimate_task_duration(title, "", "MEDIUM")
        
        new_task = Task(
            user_id=current_user.id,
            title=title,
            estimated_minutes=ai_estimate.estimated_minutes,
            priority="MEDIUM",
            difficulty="MEDIUM",
            energy_required="MEDIUM",
            completion_risk=ai_estimate.missed_deadline_risk,
            ai_recommendation=ai_estimate.recommendation
        )
        db.add(new_task)
        await db.commit()
        await db.refresh(new_task)
        executed_details = f"CREATED_TASK: ID={new_task.id}"
        
        # Log Activity
        db.add(ActivityLog(user_id=current_user.id, action="VOICE_TASK_CREATED", details=f"Voice created task '{title}'."))
        await db.commit()
        
    elif ai_intent.intent == "START_FOCUS_MODE":
        duration = ai_intent.parameters.get("duration_minutes", 25)
        # Create focus session
        session = FocusSession(
            user_id=current_user.id,
            duration_minutes=duration,
            state="COMPLETED",
            notes="Started via voice assistant."
        )
        db.add(session)
        await db.commit()
        executed_details = f"STARTED_FOCUS_MODE: duration={duration}m"
        
        # Log Activity
        db.add(ActivityLog(user_id=current_user.id, action="VOICE_FOCUS_STARTED", details=f"Voice started {duration}m focus session."))
        await db.commit()
        
    elif ai_intent.intent == "SHOW_CALENDAR":
        executed_details = "SHOW_CALENDAR_TIMELINE"
    elif ai_intent.intent == "REBUILD_SCHEDULE":
        executed_details = "REBUILD_SCHEDULE"
    else:
        executed_details = "UNKNOWN_INTENT_LOGGED"
        
    # 3. Log into Voice History
    history = VoiceHistory(
        user_id=current_user.id,
        transcript=req.speech_text,
        detected_intent=ai_intent.intent,
        response_text=ai_intent.speak_response,
        executed_action=executed_details
    )
    db.add(history)
    await db.commit()
    await db.refresh(history)
    
    return history
