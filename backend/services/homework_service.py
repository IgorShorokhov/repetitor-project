"""Service for homeworks, actual/past separation, and student submissions."""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from backend.repositories.homeworks_repo import HomeworksRepository
from backend.utils.multipart import UploadedFile
from backend.utils.validators import (
    NotFoundError,
    ValidationError,
    optional_text,
    parse_datetime_comparable,
    parse_positive_int,
    require_non_empty,
    sanitize_filename,
    validate_choice,
    validate_iso_datetime,
)


ALLOWED_SUBMISSION_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".heic"}
REVIEW_STATUSES = ("submitted", "reviewed", "needs_revision")


def is_homework_actual(hw: Dict[str, Any], now: Optional[datetime] = None) -> bool:
    """Determine if a homework belongs to 'actual' or 'past' (не актуальные)."""
    if hw.get("is_archived"):
        return False
    current_time = now or datetime.now()
    try:
        due_dt = parse_datetime_comparable(hw["due_at"])
        return due_dt >= current_time
    except Exception:
        return True


def _strip_ai_fields(sub: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not sub:
        return sub
    cleaned = dict(sub)
    cleaned.pop("ai_suggested_score", None)
    cleaned.pop("ai_suggested_status", None)
    cleaned.pop("ai_suggested_comment", None)
    return cleaned


class HomeworkService:
    def __init__(self, repo: HomeworksRepository, submissions_dir: Path, max_upload_bytes: int):
        self.repo = repo
        self.submissions_dir = submissions_dir
        self.max_upload_bytes = max_upload_bytes
        self.assistant_service = None

    def set_assistant_service(self, assistant_service: Any) -> None:
        self.assistant_service = assistant_service

    def list_homeworks(self, student_name: Optional[str] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
        all_hws = self.repo.list_homeworks()
        all_subs = self.repo.list_submissions()

        subs_by_hw: Dict[int, List[Dict[str, Any]]] = {}
        for sub in all_subs:
            subs_by_hw.setdefault(sub["homework_id"], []).append(sub)

        actual: List[Dict[str, Any]] = []
        past: List[Dict[str, Any]] = []

        for hw in all_hws:
            hw_subs = subs_by_hw.get(hw["id"], [])
            student_sub = None
            if student_name:
                target = student_name.strip().lower()
                student_sub = next(
                    (s for s in hw_subs if s["student_name"].strip().lower() == target),
                    None,
                )

            actual_flag = is_homework_actual(hw, now=now)
            enriched = {
                **hw,
                "is_actual": actual_flag,
                "actual_state": "actual" if actual_flag else "past",
                "submissions_count": len(hw_subs),
                "pending_review_count": sum(1 for s in hw_subs if s["status"] == "submitted"),
                "student_submission": _strip_ai_fields(student_sub),
            }
            if actual_flag:
                actual.append(enriched)
            else:
                past.append(enriched)

        return {
            "actual": actual,
            "past": past,
            "counts": {
                "actual": len(actual),
                "past": len(past),
                "pending_review": sum(1 for s in all_subs if s["status"] == "submitted"),
            },
        }

    def create_homework(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        data = {
            "title": require_non_empty(payload.get("title"), "Название задания", "title", 200),
            "subject": require_non_empty(payload.get("subject"), "Предмет", "subject", 120),
            "description": require_non_empty(payload.get("description"), "Описание задания", "description", 4000),
            "due_at": validate_iso_datetime(payload.get("due_at"), "Срок сдачи", "due_at"),
            "max_score": parse_positive_int(payload.get("max_score"), "Максимум баллов", default=10, minimum=1, maximum=100),
            "attachment_note": optional_text(payload.get("attachment_note"), 500),
            "is_archived": bool(payload.get("is_archived", False)),
        }
        created = self.repo.create_homework(data)
        created["is_actual"] = is_homework_actual(created)
        return created

    def update_homework(self, hw_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        if "title" in payload:
            updates["title"] = require_non_empty(payload["title"], "Название задания", "title", 200)
        if "subject" in payload:
            updates["subject"] = require_non_empty(payload["subject"], "Предмет", "subject", 120)
        if "description" in payload:
            updates["description"] = require_non_empty(payload["description"], "Описание задания", "description", 4000)
        if "due_at" in payload:
            updates["due_at"] = validate_iso_datetime(payload["due_at"], "Срок сдачи", "due_at")
        if "max_score" in payload:
            updates["max_score"] = parse_positive_int(payload["max_score"], "Максимум баллов", minimum=1, maximum=100)
        if "attachment_note" in payload:
            updates["attachment_note"] = optional_text(payload["attachment_note"], 500)
        if "is_archived" in payload:
            updates["is_archived"] = 1 if payload["is_archived"] else 0

        updated = self.repo.update_homework(hw_id, updates)
        if not updated:
            raise NotFoundError("Домашнее задание не найдено")
        updated["is_actual"] = is_homework_actual(updated)
        return updated

    def delete_homework(self, hw_id: int) -> None:
        existing = self.repo.get_homework(hw_id)
        if not existing:
            raise NotFoundError("Домашнее задание не найдено")
        subs = self.repo.delete_homework(hw_id)
        for sub in subs:
            for att in sub.get("attachments", []):
                fp = (self.submissions_dir / att["file_path"]).resolve()
                if self.submissions_dir.resolve() in fp.parents and fp.exists():
                    fp.unlink(missing_ok=True)
            if sub.get("file_path"):
                fp = (self.submissions_dir / sub["file_path"]).resolve()
                if self.submissions_dir.resolve() in fp.parents and fp.exists():
                    fp.unlink(missing_ok=True)

    def submit_homework(
        self,
        hw_id: int,
        fields: Dict[str, str],
        uploaded_files: Optional[List[UploadedFile]] = None,
    ) -> Dict[str, Any]:
        hw = self.repo.get_homework(hw_id)
        if not hw:
            raise NotFoundError("Домашнее задание не найдено")

        student_name = require_non_empty(fields.get("student_name"), "Имя ученика", "student_name", 120)
        answer_text = optional_text(fields.get("answer_text"), 10000)
        files_to_save = uploaded_files or []

        if answer_text:
            raise ValidationError(
                "Текстовый или Markdown-ответ от ученика не принимается: прикрепите фотографию или PDF",
                field="answer_text",
            )
        if not files_to_save:
            raise ValidationError("Прикрепите хотя бы одну фотографию или PDF-файл с решением", field="files")

        attachments: List[Dict[str, Any]] = []
        for uploaded in files_to_save:
            if len(uploaded.data) == 0:
                raise ValidationError("Один из прикреплённых файлов пустой", field="files")
            if len(uploaded.data) > self.max_upload_bytes:
                raise ValidationError("Размер файла превышает допустимый лимит", field="files")
            clean_name = sanitize_filename(uploaded.filename)
            ext = Path(clean_name).suffix.lower()
            if ext not in ALLOWED_SUBMISSION_EXTS:
                raise ValidationError(
                    "Допустимы только фотографии (PNG, JPG, WEBP, HEIC) или PDF",
                    field="files",
                )
            self.submissions_dir.mkdir(parents=True, exist_ok=True)
            stored = f"{uuid.uuid4().hex}_{clean_name}"
            (self.submissions_dir / stored).write_bytes(uploaded.data)
            attachments.append(
                {
                    "file_name": clean_name,
                    "file_path": stored,
                    "file_size": len(uploaded.data),
                }
            )

        first = attachments[0] if attachments else {"file_name": "", "file_path": "", "file_size": 0}
        created = self.repo.create_submission(
            {
                "homework_id": hw_id,
                "student_name": student_name,
                "answer_text": answer_text,
                "file_name": first["file_name"],
                "file_path": first["file_path"],
                "file_size": first["file_size"],
                "attachments": attachments,
            }
        )
        if self.assistant_service is not None:
            draft = self.assistant_service.generate_homework_review_draft(
                hw, created, self.submissions_dir, raise_on_error=False
            )
            if draft:
                self.repo.set_ai_review_draft(
                    created["id"],
                    suggested_score=draft["score"],
                    suggested_status=draft["status"],
                    suggested_comment=draft["comment"],
                )
        return _strip_ai_fields(created)

    def generate_ai_review_draft(self, submission_id: int) -> Dict[str, Any]:
        if self.assistant_service is None:
            raise ValidationError("ИИ-помощник не подключён")
        sub = self.repo.get_submission(submission_id)
        if not sub:
            raise NotFoundError("Ответ ученика не найден")
        hw = self.repo.get_homework(sub["homework_id"])
        if not hw:
            raise NotFoundError("Домашнее задание не найдено")
        draft = self.assistant_service.generate_homework_review_draft(
            hw, sub, self.submissions_dir, raise_on_error=True
        )
        if not draft:
            raise ValidationError("Не удалось сформировать черновик проверки от ИИ", status_code=502)
        updated = self.repo.set_ai_review_draft(
            submission_id,
            suggested_score=draft["score"],
            suggested_status=draft["status"],
            suggested_comment=draft["comment"],
        )
        if not updated:
            raise NotFoundError("Ответ ученика не найден")
        return updated

    def list_submissions(
        self,
        homework_id: Optional[int] = None,
        student_name: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if status and status not in REVIEW_STATUSES:
            raise ValidationError("Некорректный фильтр статуса проверки")
        return self.repo.list_submissions(homework_id=homework_id, student_name=student_name, status=status)

    def review_submission(self, submission_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        sub = self.repo.get_submission(submission_id)
        if not sub:
            raise NotFoundError("Ответ ученика не найден")

        status = validate_choice(payload.get("status", "reviewed"), ("reviewed", "needs_revision"), "Статус проверки", "status")
        score = None
        if payload.get("score") is not None and payload.get("score") != "":
            score = parse_positive_int(
                payload["score"],
                "Оценка (баллы)",
                minimum=0,
                maximum=sub.get("homework_max_score", 100),
            )
        comment = optional_text(payload.get("teacher_comment"), 2000)

        updated = self.repo.review_submission(submission_id, status=status, score=score, teacher_comment=comment)
        if not updated:
            raise NotFoundError("Ответ ученика не найден")
        return updated

    def get_submission_file(self, submission_id: int, index: int = 0) -> Dict[str, Any]:
        sub = self.repo.get_submission(submission_id)
        if not sub:
            raise NotFoundError("Ответ не найден")
        attachments = sub.get("attachments") or []
        if index < 0 or index >= len(attachments):
            raise NotFoundError("Файл ответа не найден")
        att = attachments[index]
        fp = (self.submissions_dir / att["file_path"]).resolve()
        if self.submissions_dir.resolve() not in fp.parents or not fp.exists():
            raise NotFoundError("Файл отсутствует на диске")
        return {**sub, "file_name": att["file_name"], "disk_path": fp}
