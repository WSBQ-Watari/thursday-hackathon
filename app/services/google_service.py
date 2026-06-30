import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import uuid

logger = logging.getLogger("thursday.google")

class GoogleCalendarService:
    def __init__(self):
        logger.info("Initializing Google Calendar Mock Service.")

    async def get_auth_url(self, user_id: uuid.UUID) -> str:
        # Mock OAuth redirect URL
        return "https://accounts.google.com/o/oauth2/v2/auth?client_id=mock-client-id&redirect_uri=http://localhost:8000/api/v1/calendar/callback&response_type=code"

    async def exchange_code_for_token(self, code: str, user_id: uuid.UUID) -> bool:
        logger.info(f"Exchanging mock auth code {code} for tokens.")
        return True

    async def get_events(self, user_id: uuid.UUID, start_time: datetime, end_time: datetime) -> List[Dict[str, Any]]:
        # Return standard mock calendar events
        logger.info(f"Fetching calendar events from {start_time} to {end_time}")
        return [
            {
                "external_event_id": "google-evt-101",
                "title": "DeepMind Project Sync",
                "description": "Weekly status update on project infrastructure and deadlines",
                "start_time": datetime.combine(datetime.utcnow().date(), datetime.strptime("10:00", "%H:%M").time()),
                "end_time": datetime.combine(datetime.utcnow().date(), datetime.strptime("11:00", "%H:%M").time()),
                "location": "Google Meet",
                "status": "CONFIRMED",
                "is_all_day": False
            },
            {
                "external_event_id": "google-evt-102",
                "title": "Design Systems Review",
                "description": "Reviewing Apple-style liquid glass design implementation",
                "start_time": datetime.combine(datetime.utcnow().date(), datetime.strptime("14:30", "%H:%M").time()),
                "end_time": datetime.combine(datetime.utcnow().date(), datetime.strptime("15:30", "%H:%M").time()),
                "location": "Linear Room",
                "status": "CONFIRMED",
                "is_all_day": False
            }
        ]

    async def create_event(self, user_id: uuid.UUID, event_data: Dict[str, Any]) -> Dict[str, Any]:
        logger.info(f"Creating mock event: {event_data.get('title')}")
        return {
            "external_event_id": f"google-evt-{uuid.uuid4().hex[:6]}",
            **event_data
        }

    async def update_event(self, user_id: uuid.UUID, event_id: str, event_data: Dict[str, Any]) -> Dict[str, Any]:
        logger.info(f"Updating mock event {event_id}")
        return {
            "external_event_id": event_id,
            **event_data
        }

    async def delete_event(self, user_id: uuid.UUID, event_id: str) -> bool:
        logger.info(f"Deleting mock event {event_id}")
        return True


class GmailService:
    def __init__(self):
        logger.info("Initializing Gmail Mock Service.")

    async def get_messages(self, user_id: uuid.UUID, max_results: int = 5) -> List[Dict[str, Any]]:
        logger.info(f"Fetching Gmail inbox messages (limit {max_results})")
        return [
            {
                "id": "gmail-msg-201",
                "subject": "URGENT: Submit Q3 Budget Proposal by Thursday!",
                "sender": "finance@deepmind.google.com",
                "snippet": "Hi team, please ensure you review and submit the Q3 resource requirements and budget projections by Thursday afternoon at 4:00 PM."
            },
            {
                "id": "gmail-msg-202",
                "subject": "Interview Scheduled: Senior Frontend Lead",
                "sender": "recruiting@apple.com",
                "snippet": "Hello! We have scheduled an interview for tomorrow at 2:00 PM to discuss details regarding our Liquid Glass UI system designs."
            },
            {
                "id": "gmail-msg-203",
                "subject": "Gym Membership Bill Invoice",
                "sender": "billing@fitnessclub.com",
                "snippet": "Your monthly membership charge of $60 is due on July 5th, 2026. Please update payment method if needed."
            }
        ]

calendar_service = GoogleCalendarService()
gmail_service = GmailService()
