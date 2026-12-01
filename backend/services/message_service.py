"""Service for student-to-teacher messages with hidden AI draft generation."""

from typing import Any, Dict, List, Optional

from backend.repositories.messages_repo import MessagesRepository
from backend.services.assistant_service import AssistantService
from backend.utils.validators import NotFoundError, require_non_empty


class MessageService:
    def __init__(self, repo: MessagesRepository, assistant_service: AssistantService) -> None:
        self.repo = repo
        self.assistant_service = assistant_service

    def list_messages(self, role: str = "student", student_name: Optional[str] = None) -> List[Dict[str, Any]]:
        is_teacher = role == "teacher"
        target_student = None if is_teacher else require_non_empty(student_name or "Иван Петров", "Имя ученика", "student_name", 120)
        return self.repo.list_messages(student_name=target_student, include_draft=is_teacher)

    def create_student_message(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        student_name = require_non_empty(payload.get("student_name"), "Имя ученика", "student_name", 120)
        student_text = require_non_empty(payload.get("message"), "Сообщение", "message", 4000)

        ai_draft, ai_tools = self.assistant_service.generate_teacher_message_draft(
            student_name, student_text, raise_on_error=False
        )
        created = self.repo.create_message(
            student_name=student_name,
            student_text=student_text,
            ai_draft_reply=ai_draft,
            ai_draft_tools=ai_tools,
        )
        # Never leak AI draft back to the student who sent the message
        return {
            "id": created["id"],
            "student_name": created["student_name"],
            "student_text": created["student_text"],
            "teacher_reply": created["teacher_reply"],
            "status": created["status"],
            "created_at": created["created_at"],
            "replied_at": created["replied_at"],
        }

    def regenerate_ai_draft(self, message_id: int) -> Dict[str, Any]:
        msg = self.repo.get_message(message_id, include_draft=True)
        if not msg:
            raise NotFoundError("Сообщение не найдено")
        ai_draft, ai_tools = self.assistant_service.generate_teacher_message_draft(
            msg["student_name"], msg["student_text"], raise_on_error=True
        )
        updated = self.repo.set_ai_draft(message_id, ai_draft, ai_tools)
        if not updated:
            raise NotFoundError("Сообщение не найдено")
        return updated

    def send_teacher_reply(self, message_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        reply_text = require_non_empty(payload.get("teacher_reply"), "Ответ ученику", "teacher_reply", 5000)
        updated = self.repo.reply_message(message_id, reply_text)
        if not updated:
            raise NotFoundError("Сообщение не найдено")
        return updated
