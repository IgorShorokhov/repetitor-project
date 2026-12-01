"""Read-only tool definitions, executor, and lazy-RAG system prompt for the AI Assistant."""

import json
from typing import Any, Dict, List

from backend.services.archive_service import ArchiveService
from backend.services.exam_service import ExamService
from backend.services.homework_service import HomeworkService
from backend.services.lesson_service import LessonService
from backend.utils.pdf_reader import extract_pdf_text


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_lessons",
            "description": "Получить список онлайн-занятий (темы, предметы, расписание, статус live/upcoming/finished, заметки и ссылки Телемост).",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_archives",
            "description": "Найти PDF-конспекты прошедших занятий по ключевому слову или предмету. Возвращает список метаданных с archive_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Поисковый запрос по названию или описанию конспекта"},
                    "subject": {"type": "string", "description": "Фильтр по предмету (например, Математика (ЕГЭ))"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_archive_pdf",
            "description": "Прочитать текстовое содержимое конкретного PDF-конспекта по его archive_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "archive_id": {"type": "integer", "description": "ID конспекта из search_archives"},
                },
                "required": ["archive_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_homeworks",
            "description": "Получить список домашних заданий (актуальных и не актуальных) со статусом сдачи и оценкой текущего ученика.",
            "parameters": {
                "type": "object",
                "properties": {
                    "scope": {
                        "type": "string",
                        "enum": ["all", "actual", "past"],
                        "description": "Какие задания показать: all, actual (актуальные) или past (не актуальные)",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_homework_detail",
            "description": "Прочитать полное условие домашнего задания, примечание и статус проверки работы текущего ученика по homework_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "homework_id": {"type": "integer", "description": "ID домашнего задания"},
                },
                "required": ["homework_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_exams",
            "description": "Получить список опубликованных тренировочных вариантов (ОГЭ, ЕГЭ, Проверочная) и историю попыток текущего ученика.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_exam_detail",
            "description": "Прочитать задания тренировочного варианта по variant_id и прошлые попытки ученика по нему.",
            "parameters": {
                "type": "object",
                "properties": {
                    "variant_id": {"type": "integer", "description": "ID варианта из list_exams"},
                },
                "required": ["variant_id"],
            },
        },
    },
]


def build_system_prompt(
    student_name: str, extra_instructions: str = "", page_context: str = ""
) -> str:
    """Build the default system prompt: student identity, current section, and map of materials."""
    section_line = (
        f"Текущий раздел сайта, в котором сейчас находится ученик: {page_context}.\n"
        if page_context and page_context.strip()
        else ""
    )
    base = (
        f"Ты — учебный ИИ-помощник на платформе «Online Education».\n"
        f"Сейчас с тобой общается ученик: {student_name}.\n"
        f"{section_line}\n"
        "ПРАВИЛО ДОСТУПА К МАТЕРИАЛАМ:\n"
        "У тебя в контексте НЕТ заранее загруженных конспектов, условий ДЗ, расписания или вариантов. "
        "У тебя есть только права на чтение через инструменты. Если ученик спрашивает о занятии, конспекте, домашнем задании, "
        "оценке или тренировочном варианте — сам найди нужные материалы по карте ниже:\n"
        "1. Занятия и ссылки Телемост -> вызови `list_lessons()`.\n"
        "2. Архив PDF-конспектов -> сначала найди нужный документ через `search_archives(query, subject)`, "
        "а затем прочитай его текст через `read_archive_pdf(archive_id)`.\n"
        "3. Домашние задания и статус сдачи этого ученика -> сначала посмотри список через `list_homeworks(scope)`, "
        "а для чтения условий и комментариев преподавателя вызови `get_homework_detail(homework_id)`.\n"
        "4. Тренировочные варианты ОГЭ/ЕГЭ/Проверочные -> список через `list_exams()`, "
        "задания конкретного варианта через `get_exam_detail(variant_id)`.\n\n"
        "Правила общения:\n"
        "- Отвечай на русском языке, понятно, по делу и опирайся только на найденные данные (не выдумывай темы, даты или оценки).\n"
        "- Если ученик просит помочь с задачей из ДЗ или варианта, объясняй ход решения и давай наводящие шаги, помогая разобраться в материале.\n"
        "- У тебя нет прав на изменение, удаление или отправку работ — ты работаешь только в режиме чтения."
    )
    extra = (extra_instructions or "").strip()
    if extra:
        base += f"\n\nДополнительные указания преподавателя:\n{extra}"
    return base


class AIToolExecutor:
    """Executes strictly read-only assistant tool calls scoped to the current student."""

    def __init__(
        self,
        lesson_service: LessonService,
        archive_service: ArchiveService,
        homework_service: HomeworkService,
        exam_service: ExamService,
    ) -> None:
        self.lesson_service = lesson_service
        self.archive_service = archive_service
        self.homework_service = homework_service
        self.exam_service = exam_service

    def execute(self, name: str, args: Dict[str, Any], student_name: str) -> str:
        try:
            if name == "list_lessons":
                data = self.lesson_service.list_lessons()
                return json.dumps(data, ensure_ascii=False)

            if name == "search_archives":
                items = self.archive_service.list_archives(
                    subject=args.get("subject"),
                    query=args.get("query"),
                )
                brief = [
                    {
                        "archive_id": a["id"],
                        "title": a["title"],
                        "subject": a["subject"],
                        "lesson_date": a["lesson_date"],
                        "summary": a["summary"],
                        "page_count": a["page_count"],
                        "file_name": a["file_name"],
                    }
                    for a in items
                ]
                return json.dumps({"items": brief}, ensure_ascii=False)

            if name == "read_archive_pdf":
                archive_id = int(args["archive_id"])
                info = self.archive_service.get_archive_file(archive_id)
                pdf_text = extract_pdf_text(info["disk_path"])
                return json.dumps(
                    {
                        "archive_id": info["id"],
                        "title": info["title"],
                        "subject": info["subject"],
                        "lesson_date": info["lesson_date"],
                        "page_count": info["page_count"],
                        "content_text": pdf_text,
                    },
                    ensure_ascii=False,
                )

            if name == "list_homeworks":
                scope = args.get("scope", "all")
                data = self.homework_service.list_homeworks(student_name=student_name)

                def simplify(hw: Dict[str, Any], is_actual: bool) -> Dict[str, Any]:
                    sub = hw.get("student_submission")
                    return {
                        "homework_id": hw["id"],
                        "title": hw["title"],
                        "subject": hw["subject"],
                        "due_at": hw["due_at"],
                        "max_score": hw["max_score"],
                        "is_actual": is_actual,
                        "submission_status": sub["status"] if sub else "not_submitted",
                        "score": sub.get("score") if sub else None,
                    }

                result: Dict[str, Any] = {}
                if scope in ("all", "actual"):
                    result["actual"] = [simplify(h, True) for h in data["actual"]]
                if scope in ("all", "past"):
                    result["past"] = [simplify(h, False) for h in data["past"]]
                return json.dumps(result, ensure_ascii=False)

            if name == "get_homework_detail":
                hw_id = int(args["homework_id"])
                data = self.homework_service.list_homeworks(student_name=student_name)
                found = next(
                    (h for h in (data["actual"] + data["past"]) if h["id"] == hw_id),
                    None,
                )
                if not found:
                    return json.dumps({"error": "Домашнее задание не найдено"}, ensure_ascii=False)
                sub = found.get("student_submission")
                return json.dumps(
                    {
                        "homework_id": found["id"],
                        "title": found["title"],
                        "subject": found["subject"],
                        "due_at": found["due_at"],
                        "max_score": found["max_score"],
                        "is_actual": found["is_actual"],
                        "description": found["description"],
                        "attachment_note": found["attachment_note"],
                        "student_submission": {
                            "status": sub["status"],
                            "score": sub["score"],
                            "teacher_comment": sub["teacher_comment"],
                            "submitted_at": sub["submitted_at"],
                            "files": [a["file_name"] for a in sub.get("attachments", [])],
                        }
                        if sub
                        else None,
                    },
                    ensure_ascii=False,
                )

            if name == "list_exams":
                variants = self.exam_service.list_variants(role="student")
                attempts = self.exam_service.list_attempts(student_name=student_name)
                return json.dumps(
                    {
                        "variants": [
                            {
                                "variant_id": v["id"],
                                "title": v["title"],
                                "exam_type": v["exam_type"],
                                "subject": v["subject"],
                                "question_count": v["question_count"],
                                "total_points": v["total_points"],
                                "duration_min": v["duration_min"],
                            }
                            for v in variants
                        ],
                        "student_attempts": [
                            {
                                "attempt_id": a["id"],
                                "variant_id": a["variant_id"],
                                "variant_title": a["variant_title"],
                                "total_score": a["total_score"],
                                "max_score": a["max_score"],
                                "status": a["status"],
                                "teacher_comment": a["teacher_comment"],
                                "submitted_at": a["submitted_at"],
                            }
                            for a in attempts
                        ],
                    },
                    ensure_ascii=False,
                )

            if name == "get_exam_detail":
                variant_id = int(args["variant_id"])
                detail = self.exam_service.get_variant_detail(variant_id, role="student")
                attempts = self.exam_service.list_attempts(variant_id=variant_id, student_name=student_name)
                return json.dumps(
                    {
                        "variant": detail,
                        "student_attempts": attempts,
                    },
                    ensure_ascii=False,
                )

            return json.dumps({"error": f"Неизвестный инструмент: {name}"}, ensure_ascii=False)
        except Exception as exc:
            return json.dumps({"error": str(exc)}, ensure_ascii=False)
