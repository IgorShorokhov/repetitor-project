"""Input validation and sanitization helpers."""

from datetime import datetime, timezone
import re
from typing import Any, Iterable, Optional
from urllib.parse import urlparse


class ValidationError(Exception):
    """Raised when client input fails validation."""

    def __init__(self, message: str, status_code: int = 400, field: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field


class NotFoundError(Exception):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Ресурс не найден"):
        super().__init__(message)
        self.message = message


def require_non_empty(value: Any, field_label: str, field_name: Optional[str] = None, max_len: int = 500) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"Поле «{field_label}» должно быть строкой", field=field_name)
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"Поле «{field_label}» обязательно для заполнения", field=field_name)
    if len(cleaned) > max_len:
        raise ValidationError(
            f"Поле «{field_label}» превышает допустимую длину ({max_len} символов)",
            field=field_name,
        )
    return cleaned


def optional_text(value: Any, max_len: int = 5000) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError("Текстовое поле должно быть строкой")
    cleaned = value.strip()
    if len(cleaned) > max_len:
        raise ValidationError(f"Текст слишком длинный (максимум {max_len} символов)")
    return cleaned


def validate_url(value: Any, field_label: str = "Ссылка", field_name: str = "telemost_url") -> str:
    url = require_non_empty(value, field_label, field_name=field_name, max_len=1000)
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError(
            f"Поле «{field_label}» должно содержать корректный URL (https://...)",
            field=field_name,
        )
    return url


def parse_positive_int(value: Any, field_label: str, default: Optional[int] = None, minimum: int = 1, maximum: int = 1000) -> int:
    if value is None or value == "":
        if default is not None:
            return default
        raise ValidationError(f"Поле «{field_label}» обязательно")
    try:
        num = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Поле «{field_label}» должно быть целым числом") from exc
    if num < minimum or num > maximum:
        raise ValidationError(f"Поле «{field_label}» должно быть в диапазоне от {minimum} до {maximum}")
    return num


def validate_choice(value: Any, allowed: Iterable[str], field_label: str, field_name: Optional[str] = None) -> str:
    allowed_list = list(allowed)
    if not isinstance(value, str) or value.strip() not in allowed_list:
        raise ValidationError(
            f"Недопустимое значение поля «{field_label}». Допустимо: {', '.join(allowed_list)}",
            field=field_name,
        )
    return value.strip()


def validate_iso_datetime(value: Any, field_label: str = "Дата и время", field_name: str = "scheduled_at") -> str:
    raw = require_non_empty(value, field_label, field_name=field_name, max_len=64)
    normalized = raw.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValidationError(
            f"Поле «{field_label}» должно быть в формате ISO (например, 2026-12-01T18:00)",
            field=field_name,
        ) from exc
    if dt.tzinfo is None:
        return dt.strftime("%Y-%m-%dT%H:%M")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_datetime_comparable(raw: str) -> datetime:
    """Parse stored ISO datetime string into naive local/UTC comparable datetime."""
    cleaned = raw.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def sanitize_filename(filename: str) -> str:
    base = filename.replace("\\", "/").split("/")[-1].strip()
    base = re.sub(r"[^\w.\-()\u0400-\u04FF ]+", "_", base)
    base = base.strip(" .")
    return base or "document"


def verify_pdf_bytes(data: bytes, filename: str) -> None:
    if not data:
        raise ValidationError("Файл пустой", field="file")
    if not filename.lower().endswith(".pdf"):
        raise ValidationError("Архив занятия должен быть в формате PDF (.pdf)", field="file")
    if not data.lstrip()[:5].startswith(b"%PDF-"):
        raise ValidationError("Загруженный файл не является корректным PDF-документом", field="file")
