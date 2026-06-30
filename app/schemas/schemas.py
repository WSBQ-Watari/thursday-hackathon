from datetime import datetime, date, time
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, EmailStr, Field, ConfigDict
import uuid

# --- BASE SCHEMA ---
class AppBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

# --- USER SCHEMAS ---
class UserBase(AppBase):
    email: EmailStr
    full_name: Optional[str] = None
    role: str = "user"

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: uuid.UUID
    firebase_uid: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

# --- SETTINGS SCHEMAS ---
class SettingsResponse(AppBase):
    id: uuid.UUID
    user_id: uuid.UUID
    daily_start_time: time
    daily_end_time: time
    voice_enabled: bool
    fcm_token: Optional[str] = None
    google_sync_enabled: bool
    created_at: datetime
    updated_at: datetime

class SettingsUpdate(BaseModel):
    daily_start_time: Optional[time] = None
    daily_end_time: Optional[time] = None
    voice_enabled: Optional[bool] = None
    fcm_token: Optional[str] = None
    google_sync_enabled: Optional[bool] = None

# --- TASK SCHEMAS ---
class TaskBase(AppBase):
    title: str = Field(..., max_length=255)
    description: Optional[str] = None
    deadline: Optional[datetime] = None
    estimated_minutes: int = Field(30, ge=1)
    actual_minutes: int = Field(0, ge=0)
    priority: str = "MEDIUM" # HIGH, MEDIUM, LOW
    difficulty: str = "MEDIUM" # EASY, MEDIUM, HARD
    energy_required: str = "MEDIUM" # LOW, MEDIUM, HIGH
    category: str = "Work"
    tags: Optional[List[str]] = None
    recurrence_pattern: str = "NONE" # NONE, DAILY, WEEKLY

class TaskCreate(TaskBase):
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    deadline: Optional[datetime] = None
    estimated_minutes: Optional[int] = None
    actual_minutes: Optional[int] = None
    priority: Optional[str] = None
    difficulty: Optional[str] = None
    completion_risk: Optional[float] = None
    energy_required: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    is_completed: Optional[bool] = None
    is_archived: Optional[bool] = None
    recurrence_pattern: Optional[str] = None
    ai_recommendation: Optional[str] = None

class TaskResponse(TaskBase):
    id: uuid.UUID
    user_id: uuid.UUID
    completion_risk: float
    is_completed: bool
    completed_at: Optional[datetime] = None
    is_archived: bool
    archived_at: Optional[datetime] = None
    ai_recommendation: Optional[str] = None
    created_at: datetime
    updated_at: datetime

# --- SCHEDULE SCHEMAS ---
class ScheduleBase(AppBase):
    task_id: Optional[uuid.UUID] = None
    date: date
    start_time: datetime
    end_time: datetime
    title: str
    category: str = "WORK" # WORK, BREAK, SLEEP, LEISURE, HABIT
    is_locked: bool = False

class ScheduleCreate(ScheduleBase):
    pass

class ScheduleResponse(ScheduleBase):
    id: uuid.UUID
    user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

# --- CALENDAR EVENT SCHEMAS ---
class CalendarEventBase(AppBase):
    external_event_id: Optional[str] = None
    title: str
    description: Optional[str] = None
    start_time: datetime
    end_time: datetime
    location: Optional[str] = None
    status: str = "CONFIRMED"
    is_all_day: bool = False

class CalendarEventCreate(CalendarEventBase):
    pass

class CalendarEventResponse(CalendarEventBase):
    id: uuid.UUID
    user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

# --- HABIT SCHEMAS ---
class HabitBase(AppBase):
    title: str
    description: Optional[str] = None
    frequency: str = "DAILY"

class HabitCreate(HabitBase):
    pass

class HabitResponse(HabitBase):
    id: uuid.UUID
    user_id: uuid.UUID
    streak: int
    best_streak: int
    last_completed: Optional[date] = None
    created_at: datetime
    updated_at: datetime

# --- ANALYTICS SCHEMAS ---
class AnalyticsResponse(AppBase):
    id: uuid.UUID
    user_id: uuid.UUID
    date: date
    focus_score: float
    completion_rate: float
    focus_minutes: int
    tasks_completed: int
    created_at: datetime

# --- FOCUS SESSION SCHEMAS ---
class FocusSessionCreate(BaseModel):
    task_id: Optional[uuid.UUID] = None
    duration_minutes: int = Field(..., ge=1)
    state: str = "COMPLETED" # COMPLETED, ABORTED
    notes: Optional[str] = None

class FocusSessionResponse(AppBase):
    id: uuid.UUID
    user_id: uuid.UUID
    task_id: Optional[uuid.UUID] = None
    duration_minutes: int
    state: str
    notes: Optional[str] = None
    created_at: datetime

# --- PRODUCTIVITY INSIGHTS ---
class ProductivityInsightResponse(AppBase):
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    content: str
    category: str
    score_impact: float
    is_actioned: bool
    created_at: datetime

# --- EMAIL TASK SCHEMAS ---
class EmailTaskResponse(AppBase):
    id: uuid.UUID
    user_id: uuid.UUID
    email_id: str
    subject: Optional[str] = None
    sender: Optional[str] = None
    snippet: Optional[str] = None
    extracted_task_id: Optional[uuid.UUID] = None
    status: str
    created_at: datetime

class EmailSyncRequest(BaseModel):
    max_results: int = Field(10, ge=1, le=50)

# --- NOTIFICATION SCHEMAS ---
class NotificationResponse(AppBase):
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    body: str
    type: str
    is_read: bool
    sent_at: datetime
    created_at: datetime

class NotificationTestSend(BaseModel):
    title: str
    body: str
    type: str = "AI_SUGGESTION"

# --- VOICE SCHEMAS ---
class VoiceRequest(BaseModel):
    speech_text: str

class VoiceResponse(BaseModel):
    transcript: str
    detected_intent: Optional[str] = None
    response_text: str
    executed_action: Optional[str] = None

# --- DASHBOARD RESPONSE ---
class DashboardResponse(BaseModel):
    greeting: str
    focus_score: float
    completion_prediction: float
    upcoming_deadlines: List[TaskResponse]
    today_timeline: List[ScheduleResponse]
    ai_recommendations: List[str]
    recent_progress: Dict[str, Any]
    calendar_preview: List[CalendarEventResponse]

# --- STRUCTURED AI RESPONSE SCHEMAS ---
class AIDailyPlanItem(BaseModel):
    start_time: str # HH:MM
    end_time: str # HH:MM
    title: str
    category: str # WORK, BREAK, SLEEP, LEISURE, HABIT
    task_id: Optional[str] = None

class AIDailyPlan(BaseModel):
    focus_score: float
    completion_probability: float
    focus_sessions_count: int
    tasks_order: List[str] # List of UUIDs
    hourly_schedule: List[AIDailyPlanItem]
    insight: str

class AIWeeklyGoal(BaseModel):
    day: str # Monday, Tuesday, etc.
    goal: str

class AIWeeklyPlan(BaseModel):
    insights: List[str]
    daily_goals: List[AIWeeklyGoal]

class AITaskEstimate(BaseModel):
    estimated_minutes: int
    completion_probability: float # 0.0 to 1.0
    missed_deadline_risk: float # 0.0 to 1.0
    recommendation: str

class AIExtractedTask(BaseModel):
    title: str
    description: Optional[str] = None
    deadline: Optional[str] = None # ISO format
    priority: str # HIGH, MEDIUM, LOW
    difficulty: str # EASY, MEDIUM, HARD

class AIExtractedTasks(BaseModel):
    extracted_tasks: List[AIExtractedTask]

class AIVoiceIntent(BaseModel):
    intent: str # e.g. CREATE_TASK, SHOW_CALENDAR, START_FOCUS_MODE, UNKNOWN
    parameters: Dict[str, Any]
    speak_response: str
