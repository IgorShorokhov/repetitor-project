"""Service for managing online lessons and Telemost links."""

from typing import Any, Dict, List

from backend.repositories.lessons_repo import LessonsRepository
from backend.utils.validators import (
    NotFoundError,
    optional_text,
    parse_positive_int,
    require_non_empty,
    validate_choice,
    validate_iso_datetime,
    validate_url,
)


LESSON_STATUSES = ("live", "upcoming", "finished")


class LessonService:
    def __init__(self, repo: LessonsRepository):
        self.repo = repo

    def list_lessons(self) -> Dict[str, Any]:
        items = self.repo.list_all()
        live_lesson = next((item for item in items if item["status"] == "live"), None)
        upcoming_lesson = next((item for item in items if item["status"] == "upcoming"), None)
        return {
            "items": items,
            "current": live_lesson or upcoming_lesson,
        }

    def create_lesson(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        data = {
            "subject": require_non_empty(payload.get("subject"), "Предмет", "subject", 120),
            "topic": require_non_empty(payload.get("topic"), "Тема занятия", "topic", 240),
            "teacher_name": optional_text(payload.get("teacher_name"), 120) or "Анна Сергеевна",
            "telemost_url": validate_url(payload.get("telemost_url"), "Ссылка Телемост", "telemost_url"),
            "scheduled_at": validate_iso_datetime(payload.get("scheduled_at"), "Дата и время", "scheduled_at"),
            "duration_min": parse_positive_int(payload.get("duration_min"), "Длительность (мин)", default=60, minimum=15, maximum=300),
            "status": validate_choice(payload.get("status", "upcoming"), LESSON_STATUSES, "Статус", "status"),
            "notes": optional_text(payload.get("notes"), 1000),
        }
        return self.repo.create(data)

    def update_lesson(self, lesson_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        if "subject" in payload:
            updates["subject"] = require_non_empty(payload["subject"], "Предмет", "subject", 120)
        if "topic" in payload:
            updates["topic"] = require_non_empty(payload["topic"], "Тема занятия", "topic", 240)
        if "teacher_name" in payload:
            updates["teacher_name"] = require_non_empty(payload["teacher_name"], "Преподаватель", "teacher_name", 120)
        if "telemost_url" in payload:
            updates["telemost_url"] = validate_url(payload["telemost_url"], "Ссылка Телемост", "telemost_url")
        if "scheduled_at" in payload:
            updates["scheduled_at"] = validate_iso_datetime(payload["scheduled_at"], "Дата и время", "scheduled_at")
        if "duration_min" in payload:
            updates["duration_min"] = parse_positive_int(payload["duration_min"], "Длительность", minimum=15, maximum=300)
        if "status" in payload:
            updates["status"] = validate_choice(payload["status"], LESSON_STATUSES, "Статус", "status")
        if "notes" in payload:
            updates["notes"] = optional_text(payload["notes"], 1000)

        updated = self.repo.update(lesson_id, updates)
        if not updated:
            raise NotFoundError("Занятие не найдено")
        return updated

    def delete_lesson(self, lesson_id: int) -> None:
        if not self.repo.delete(lesson_id):
            raise NotFoundError("Занятие не найдено")
