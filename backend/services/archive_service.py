"""Service for PDF lesson archive management and safe file serving."""

from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from backend.repositories.archives_repo import ArchivesRepository
from backend.utils.multipart import UploadedFile
from backend.utils.validators import (
    NotFoundError,
    ValidationError,
    optional_text,
    parse_positive_int,
    require_non_empty,
    sanitize_filename,
    verify_pdf_bytes,
)


class ArchiveService:
    def __init__(self, repo: ArchivesRepository, archives_dir: Path, max_upload_bytes: int):
        self.repo = repo
        self.archives_dir = archives_dir
        self.max_upload_bytes = max_upload_bytes

    def list_archives(self, subject: Optional[str] = None, query: Optional[str] = None) -> List[Dict[str, Any]]:
        cleaned_subject = subject.strip() if subject and subject.strip() and subject.strip() != "Все" else None
        cleaned_query = query.strip() if query and query.strip() else None
        return self.repo.list_all(subject=cleaned_subject, query=cleaned_query)

    def create_archive(self, fields: Dict[str, str], uploaded: Optional[UploadedFile]) -> Dict[str, Any]:
        if uploaded is None:
            raise ValidationError("Необходимо прикрепить PDF-файл конспекта", field="file")
        if len(uploaded.data) > self.max_upload_bytes:
            raise ValidationError("Размер PDF-файла превышает допустимый лимит", field="file")

        original_name = sanitize_filename(uploaded.filename)
        verify_pdf_bytes(uploaded.data, original_name)

        title = require_non_empty(fields.get("title"), "Название конспекта", "title", 200)
        subject = require_non_empty(fields.get("subject"), "Предмет", "subject", 120)
        lesson_date = require_non_empty(fields.get("lesson_date"), "Дата занятия", "lesson_date", 32)
        summary = optional_text(fields.get("summary"), 1000)
        page_count = parse_positive_int(fields.get("page_count"), "Количество страниц", default=1, minimum=1, maximum=500)

        self.archives_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}_{original_name}"
        dest_path = self.archives_dir / stored_name
        dest_path.write_bytes(uploaded.data)

        return self.repo.create(
            {
                "title": title,
                "subject": subject,
                "lesson_date": lesson_date,
                "summary": summary,
                "file_name": original_name,
                "file_path": stored_name,
                "file_size": len(uploaded.data),
                "page_count": page_count,
            }
        )

    def update_archive(
        self,
        archive_id: int,
        fields: Dict[str, Any],
        uploaded: Optional[UploadedFile] = None,
    ) -> Dict[str, Any]:
        existing = self.repo.get_by_id(archive_id)
        if not existing:
            raise NotFoundError("PDF-материал не найден")

        updates: Dict[str, Any] = {}
        if "title" in fields:
            updates["title"] = require_non_empty(fields["title"], "Название конспекта", "title", 200)
        if "subject" in fields:
            updates["subject"] = require_non_empty(fields["subject"], "Предмет", "subject", 120)
        if "lesson_date" in fields:
            updates["lesson_date"] = require_non_empty(fields["lesson_date"], "Дата занятия", "lesson_date", 32)
        if "summary" in fields:
            updates["summary"] = optional_text(fields["summary"], 1000)
        if "page_count" in fields:
            updates["page_count"] = parse_positive_int(
                fields["page_count"], "Количество страниц", minimum=1, maximum=500
            )

        old_file_to_delete: Optional[Path] = None
        if uploaded is not None:
            if len(uploaded.data) > self.max_upload_bytes:
                raise ValidationError("Размер PDF-файла превышает допустимый лимит", field="file")
            original_name = sanitize_filename(uploaded.filename)
            verify_pdf_bytes(uploaded.data, original_name)
            self.archives_dir.mkdir(parents=True, exist_ok=True)
            stored_name = f"{uuid.uuid4().hex}_{original_name}"
            (self.archives_dir / stored_name).write_bytes(uploaded.data)
            updates["file_name"] = original_name
            updates["file_path"] = stored_name
            updates["file_size"] = len(uploaded.data)
            old_candidate = (self.archives_dir / existing["file_path"]).resolve()
            if self.archives_dir.resolve() in old_candidate.parents:
                old_file_to_delete = old_candidate

        updated = self.repo.update(archive_id, updates)
        if not updated:
            raise NotFoundError("PDF-материал не найден")
        if old_file_to_delete and old_file_to_delete.exists():
            old_file_to_delete.unlink(missing_ok=True)
        return updated

    def get_archive_file(self, archive_id: int) -> Dict[str, Any]:
        record = self.repo.get_by_id(archive_id)
        if not record:
            raise NotFoundError("PDF-материал не найден")
        file_path = (self.archives_dir / record["file_path"]).resolve()
        if self.archives_dir.resolve() not in file_path.parents or not file_path.exists():
            raise NotFoundError("Файл PDF отсутствует на диске")
        return {**record, "disk_path": file_path}

    def delete_archive(self, archive_id: int) -> None:
        deleted = self.repo.delete(archive_id)
        if not deleted:
            raise NotFoundError("PDF-материал не найден")
        file_path = (self.archives_dir / deleted["file_path"]).resolve()
        if self.archives_dir.resolve() in file_path.parents and file_path.exists():
            file_path.unlink(missing_ok=True)
