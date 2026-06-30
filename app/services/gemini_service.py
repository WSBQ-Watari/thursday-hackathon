import json
import logging
from typing import Type, TypeVar, Optional, Any, Dict, List
from datetime import datetime, date, timedelta
from pydantic import BaseModel
import google.generativeai as genai
from app.config import settings
from app.prompts import templates
from app.schemas import schemas

logger = logging.getLogger("thursday.ai")

T = TypeVar("T", bound=BaseModel)

class GeminiService:
    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-1.5-flash")
                self.is_active = True
                logger.info("Gemini AI Service initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to configure Gemini AI: {e}")
                self.is_active = False
        else:
            self.is_active = False
            logger.warning("GEMINI_API_KEY is not set. Gemini service will run in Mock mode.")

    async def _generate_structured(
        self, 
        prompt: str, 
        system_instruction: str, 
        response_schema: Type[T],
        mock_fallback_data: Dict[str, Any]
    ) -> T:
        """
        Sends request to Gemini to get a structured JSON response conforming to response_schema.
        If API key is missing or request fails, falls back to mock_fallback_data.
        """
        if not self.is_active:
            logger.info("Generating mock AI response (Gemini inactive).")
            return response_schema.model_validate(mock_fallback_data)

        try:
            # We configure system instruction and response schema configuration
            generation_config = genai.GenerationConfig(
                response_mime_type="application/json",
                response_schema=response_schema
            )
            
            # Combine system instruction and prompt for execution
            full_prompt = f"System Instruction: {system_instruction}\n\nUser Input Context: {prompt}"
            
            # Call Gemini synchronously (or in standard run_in_executor if wanted, 
            # here we wrap in standard execution block)
            response = self.model.generate_content(
                full_prompt,
                generation_config=generation_config
            )
            
            result_text = response.text.strip()
            # Attempt to parse
            data = json.loads(result_text)
            return response_schema.model_validate(data)
            
        except Exception as e:
            logger.error(f"Gemini API call failed, falling back to mock: {e}")
            try:
                return response_schema.model_validate(mock_fallback_data)
            except Exception as validate_err:
                logger.error(f"Mock validation failed: {validate_err}")
                # return raw fallback
                return response_schema.model_validate_json(json.dumps(mock_fallback_data))

    async def generate_daily_plan(self, tasks: List[Dict], events: List[Dict], focus_score: float) -> schemas.AIDailyPlan:
        prompt = f"Tasks: {json.dumps(tasks)}\nCalendar Events: {json.dumps(events)}\nCurrent Focus Score: {focus_score}"
        
        # Build mock data
        task_uuids = [t["id"] for t in tasks] if tasks else ["a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d"]
        mock_hourly = [
            {"start_time": "09:00", "end_time": "09:30", "title": "Morning Standup & Sync", "category": "WORK"},
            {"start_time": "09:30", "end_time": "11:30", "title": f"Focus Block: {tasks[0]['title']}" if tasks else "Focus Project Block", "category": "WORK", "task_id": task_uuids[0]},
            {"start_time": "11:30", "end_time": "12:00", "title": "Coffee Break", "category": "BREAK"},
            {"start_time": "12:00", "end_time": "13:00", "title": "Process Urgent Emails", "category": "WORK"},
            {"start_time": "13:00", "end_time": "14:00", "title": "Lunch Break", "category": "BREAK"}
        ]
        mock_fallback = {
            "focus_score": min(100.0, max(0.0, focus_score + 5.0)),
            "completion_probability": 0.88,
            "focus_sessions_count": 3,
            "tasks_order": task_uuids,
            "hourly_schedule": mock_hourly,
            "insight": "We've scheduled your most difficult task first in the morning when your focus capability is high. A recovery break is scheduled right after."
        }
        
        return await self._generate_structured(
            prompt, 
            templates.PLANNER_SYSTEM_INSTRUCTION, 
            schemas.AIDailyPlan, 
            mock_fallback
        )

    async def generate_weekly_plan(self, tasks: List[Dict]) -> schemas.AIWeeklyPlan:
        prompt = f"Analyze workload for tasks: {json.dumps(tasks)}"
        mock_fallback = {
            "insights": [
                "Workload peaks on Thursday due to multiple milestone deliveries.",
                "You have 4 low-energy administrative tasks that can be batched on Friday afternoon."
            ],
            "daily_goals": [
                {"day": "Monday", "goal": "Finish research phase and establish core specs"},
                {"day": "Tuesday", "goal": "Tackle the high-difficulty coding block"},
                {"day": "Wednesday", "goal": "Mid-week progress review and client feedback sync"},
                {"day": "Thursday", "goal": "Resolve all pending pull requests and deployment checklist"},
                {"day": "Friday", "goal": "Batch administrative tasks, review week trends, and log habits"}
            ]
        }
        return await self._generate_structured(
            prompt,
            templates.PLANNER_SYSTEM_INSTRUCTION,
            schemas.AIWeeklyPlan,
            mock_fallback
        )

    async def estimate_task_duration(self, title: str, description: str, difficulty: str) -> schemas.AITaskEstimate:
        prompt = f"Title: {title}\nDescription: {description}\nDifficulty: {difficulty}"
        
        minutes = 45
        prob = 0.90
        risk = 0.10
        if difficulty == "HARD":
            minutes = 180
            prob = 0.65
            risk = 0.45
        elif difficulty == "MEDIUM":
            minutes = 90
            prob = 0.80
            risk = 0.20

        mock_fallback = {
            "estimated_minutes": minutes,
            "completion_probability": prob,
            "missed_deadline_risk": risk,
            "recommendation": f"This task has {difficulty} difficulty. Plan for a dedicated focus session without distractions. Split it if it exceeds 2 hours."
        }
        
        return await self._generate_structured(
            prompt,
            templates.TIME_ESTIMATOR_SYSTEM_INSTRUCTION,
            schemas.AITaskEstimate,
            mock_fallback
        )

    async def detect_voice_intent(self, speech_text: str) -> schemas.AIVoiceIntent:
        prompt = f"Speech Text: {speech_text}"
        
        # Simple local keyword matching for intent fallback
        lower_text = speech_text.lower()
        intent = "UNKNOWN"
        params = {"raw_text": speech_text}
        speak = "I'm not sure how to help with that. Try saying 'create task write code' or 'start focus session'."

        if "create task" in lower_text or "add task" in lower_text or "todo" in lower_text:
            intent = "CREATE_TASK"
            title = speech_text.replace("create task", "").replace("add task", "").strip()
            params = {"title": title or "New Audio Task", "deadline": None, "priority": "MEDIUM"}
            speak = f"Got it. I've created the task: {params['title']}."
        elif "calendar" in lower_text or "schedule" in lower_text or "agenda" in lower_text:
            intent = "SHOW_CALENDAR"
            speak = "Displaying your calendar timeline schedule."
        elif "focus" in lower_text or "session" in lower_text or "study" in lower_text:
            intent = "START_FOCUS_MODE"
            duration = 25
            for word in lower_text.split():
                if word.isdigit():
                    duration = int(word)
                    break
            params = {"duration_minutes": duration}
            speak = f"Focus Mode activated for {duration} minutes. Let's make progress!"
        elif "rebuild" in lower_text or "replan" in lower_text or "re-plan" in lower_text:
            intent = "REBUILD_SCHEDULE"
            speak = "Rebuilding your daily calendar schedule to optimize for remaining tasks."

        mock_fallback = {
            "intent": intent,
            "parameters": params,
            "speak_response": speak
        }
        
        return await self._generate_structured(
            prompt,
            templates.VOICE_INTENT_DETECTOR_SYSTEM_INSTRUCTION,
            schemas.AIVoiceIntent,
            mock_fallback
        )

    async def extract_tasks_from_email(self, subject: str, sender: str, snippet: str) -> schemas.AIExtractedTasks:
        prompt = f"Subject: {subject}\nSender: {sender}\nSnippet: {snippet}"
        mock_fallback = {
            "extracted_tasks": [
                {
                    "title": f"Follow up with {sender}",
                    "description": f"Ref: Email with subject '{subject}'. Content snippet: '{snippet}'",
                    "deadline": (datetime.utcnow() + timedelta(days=2)).isoformat(),
                    "priority": "HIGH" if "urgent" in snippet.lower() or "important" in snippet.lower() else "MEDIUM",
                    "difficulty": "EASY"
                }
            ]
        }
        return await self._generate_structured(
            prompt,
            templates.EMAIL_TASK_EXTRACTOR_SYSTEM_INSTRUCTION,
            schemas.AIExtractedTasks,
            mock_fallback
        )

    async def generate_focus_coaching(self, task_title: str, focus_score: float) -> str:
        # Returns simple suggestions text or structured suggestions
        prompt = f"Current Task: {task_title}\nFocus Score: {focus_score}"
        # We will wrap it in simple structured schemas for convenience
        class SuggestionSchema(BaseModel):
            suggestion: str

        mock_fallback = {
            "suggestion": f"Your focus score is {focus_score}%. For '{task_title}', put your phone on do-not-disturb, block out 25 minutes, and work strictly on one subtask. I will alarm you when it is time to stretch."
        }
        result = await self._generate_structured(
            prompt,
            templates.FOCUS_COACH_SYSTEM_INSTRUCTION,
            SuggestionSchema,
            mock_fallback
        )
        return result.suggestion

    async def generate_motivation(self, score: float, completed_count: int, total_count: int) -> str:
        prompt = f"Focus Score: {score}\nProgress: {completed_count}/{total_count} tasks"
        class QuoteSchema(BaseModel):
            quote: str
        
        mock_fallback = {
            "quote": "Success is the sum of small efforts, repeated day in and day out. You are in control of your time today."
        }
        result = await self._generate_structured(
            prompt,
            templates.MOTIVATION_GENERATOR_SYSTEM_INSTRUCTION,
            QuoteSchema,
            mock_fallback
        )
        return result.quote

    async def generate_notification_copy(self, context: str) -> Dict[str, str]:
        prompt = f"Notification context: {context}"
        class NotificationCopySchema(BaseModel):
            title: str
            body: str
        
        mock_fallback = {
            "title": "Focus session optimization",
            "body": f"Based on your habits, you have a free slot. Shall we start working on: {context}?"
        }
        result = await self._generate_structured(
            prompt,
            templates.NOTIFICATION_GENERATOR_SYSTEM_INSTRUCTION,
            NotificationCopySchema,
            mock_fallback
        )
        return {"title": result.title, "body": result.body}

# Single service instance
ai_service = GeminiService()
