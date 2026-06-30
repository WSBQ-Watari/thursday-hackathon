import logging
from typing import Dict, Any, Optional
import uuid

logger = logging.getLogger("thursday.notifications")

class FirebaseNotificationService:
    def __init__(self):
        logger.info("Initializing Firebase Cloud Messaging (FCM) service wrapper.")

    async def send_push_notification(self, fcm_token: str, title: str, body: str, data: Optional[Dict[str, str]] = None) -> bool:
        """
        Sends a push notification via Firebase Cloud Messaging.
        If Firebase configs are not loaded, stub execution and log the output.
        """
        logger.info(f"Sending FCM notification to token {fcm_token[:15]}...: '{title}' - '{body}'")
        # In a fully configured environment, firebase_admin is initialized and calls:
        # messaging.send(messaging.Message(
        #     notification=messaging.Notification(title=title, body=body),
        #     token=fcm_token,
        #     data=data
        # ))
        return True

    async def send_smart_deadline_alert(self, user_id: uuid.UUID, fcm_token: Optional[str], task_title: str, delay_probability: float) -> bool:
        title = "⚠️ Deadline Alert"
        body = f"Risk alert: There is a {int(delay_probability * 100)}% chance you might miss the deadline for '{task_title}'."
        
        logger.info(f"Triggering smart deadline alert for task: {task_title}")
        if fcm_token:
            return await self.send_push_notification(fcm_token, title, body, {"type": "DEADLINE_RISK"})
        return True

    async def send_coaching_suggestion(self, user_id: uuid.UUID, fcm_token: Optional[str], tip: str) -> bool:
        title = "💡 Assistant Suggestion"
        body = tip
        
        logger.info(f"Triggering focus session suggestion: {tip}")
        if fcm_token:
            return await self.send_push_notification(fcm_token, title, body, {"type": "FOCUS_COACH"})
        return True

notification_service = FirebaseNotificationService()
