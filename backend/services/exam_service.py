"""Service for practice exam variants (ОГЭ/ЕГЭ/Проверочная), auto-grading, and teacher review."""

from typing import Any, Dict, List, Optional

from backend.repositories.exams_repo import ExamsRepository
from backend.utils.validators import (
    NotFoundError,
    ValidationError,
    optional_text,
    parse_positive_int,
    require_non_empty,
    validate_choice,
)


EXAM_TYPES = ("ОГЭ", "ЕГЭ", "Проверочная")
QUESTION_TYPES = ("single_choice", "short_answer", "detailed")


def _normalize_answer(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().lower().replace(",", ".")


class ExamService:
    def __init__(self, repo: ExamsRepository):
        self.repo = repo

    def list_variants(self, role: str = "student", exam_type: Optional[str] = None) -> List[Dict[str, Any]]:
        published_only = role != "teacher"
        cleaned_type = exam_type.strip() if exam_type and exam_type.strip() and exam_type.strip() != "Все" else None
        if cleaned_type and cleaned_type not in EXAM_TYPES:
            raise ValidationError("Неизвестный тип экзамена")
        return self.repo.list_variants(published_only=published_only, exam_type=cleaned_type)

    def get_variant_detail(self, variant_id: int, role: str = "student") -> Dict[str, Any]:
        variant = self.repo.get_variant(variant_id)
        if not variant:
            raise NotFoundError("Вариант не найден")
        if role != "teacher" and not variant["is_published"]:
            raise NotFoundError("Вариант пока не опубликован преподавателем")

        questions = self.repo.list_questions(variant_id)
        if role != "teacher":
            sanitized = []
            for q in questions:
                q_copy = {
                    "id": q["id"],
                    "variant_id": q["variant_id"],
                    "order_index": q["order_index"],
                    "question_type": q["question_type"],
                    "prompt": q["prompt"],
                    "options": q["options"],
                    "points": q["points"],
                }
                sanitized.append(q_copy)
            questions = sanitized

        return {**variant, "questions": questions}

    def create_variant(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        data = {
            "title": require_non_empty(payload.get("title"), "Название варианта", "title", 200),
            "exam_type": validate_choice(payload.get("exam_type"), EXAM_TYPES, "Формат работы", "exam_type"),
            "subject": require_non_empty(payload.get("subject"), "Предмет", "subject", 120),
            "description": optional_text(payload.get("description"), 1500),
            "duration_min": parse_positive_int(payload.get("duration_min"), "Время (мин)", default=45, minimum=5, maximum=360),
            "is_published": bool(payload.get("is_published", True)),
        }
        return self.repo.create_variant(data)

    def update_variant(self, variant_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        if "title" in payload:
            updates["title"] = require_non_empty(payload["title"], "Название варианта", "title", 200)
        if "exam_type" in payload:
            updates["exam_type"] = validate_choice(payload["exam_type"], EXAM_TYPES, "Формат работы", "exam_type")
        if "subject" in payload:
            updates["subject"] = require_non_empty(payload["subject"], "Предмет", "subject", 120)
        if "description" in payload:
            updates["description"] = optional_text(payload["description"], 1500)
        if "duration_min" in payload:
            updates["duration_min"] = parse_positive_int(payload["duration_min"], "Время (мин)", minimum=5, maximum=360)
        if "is_published" in payload:
            updates["is_published"] = 1 if payload["is_published"] else 0

        updated = self.repo.update_variant(variant_id, updates)
        if not updated:
            raise NotFoundError("Вариант не найден")
        return updated

    def delete_variant(self, variant_id: int) -> None:
        if not self.repo.delete_variant(variant_id):
            raise NotFoundError("Вариант не найден")

    def add_question(self, variant_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        variant = self.repo.get_variant(variant_id)
        if not variant:
            raise NotFoundError("Вариант не найден")

        q_type = validate_choice(payload.get("question_type"), QUESTION_TYPES, "Тип задания", "question_type")
        prompt = require_non_empty(payload.get("prompt"), "Формулировка задания", "prompt", 3000)
        points = parse_positive_int(payload.get("points"), "Баллы", default=1, minimum=1, maximum=20)
        explanation = optional_text(payload.get("explanation"), 2000)

        options: List[str] = []
        correct_answer = optional_text(payload.get("correct_answer"), 500)

        if q_type == "single_choice":
            raw_options = payload.get("options")
            if not isinstance(raw_options, list):
                raise ValidationError("Для задания с выбором ответа передайте список вариантов", field="options")
            options = [str(opt).strip() for opt in raw_options if str(opt).strip()]
            if len(options) < 2:
                raise ValidationError("Укажите минимум 2 варианта ответа", field="options")
            if not correct_answer or correct_answer not in options:
                raise ValidationError("Выберите правильный вариант из списка", field="correct_answer")
        elif q_type == "short_answer":
            if not correct_answer:
                raise ValidationError("Укажите эталонный краткий ответ для автопроверки", field="correct_answer")

        return self.repo.add_question(
            variant_id,
            {
                "question_type": q_type,
                "prompt": prompt,
                "options": options,
                "correct_answer": correct_answer,
                "points": points,
                "explanation": explanation,
            },
        )

    def update_question(self, question_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        existing = self.repo.get_question(question_id)
        if not existing:
            raise NotFoundError("Задание не найдено")

        q_type = (
            validate_choice(payload["question_type"], QUESTION_TYPES, "Тип задания", "question_type")
            if "question_type" in payload
            else existing["question_type"]
        )
        prompt = (
            require_non_empty(payload["prompt"], "Формулировка задания", "prompt", 3000)
            if "prompt" in payload
            else existing["prompt"]
        )
        points = (
            parse_positive_int(payload["points"], "Баллы", minimum=1, maximum=20)
            if "points" in payload
            else existing["points"]
        )
        order_index = (
            parse_positive_int(payload["order_index"], "Порядковый номер", minimum=1, maximum=500)
            if "order_index" in payload
            else existing["order_index"]
        )
        explanation = (
            optional_text(payload["explanation"], 2000)
            if "explanation" in payload
            else existing["explanation"]
        )
        correct_answer = (
            optional_text(payload["correct_answer"], 500)
            if "correct_answer" in payload
            else existing["correct_answer"]
        )

        options = existing.get("options", [])
        if "options" in payload:
            raw_options = payload["options"]
            if not isinstance(raw_options, list):
                raise ValidationError("Варианты ответа должны быть списком", field="options")
            options = [str(opt).strip() for opt in raw_options if str(opt).strip()]

        if q_type == "single_choice":
            if len(options) < 2:
                raise ValidationError("Укажите минимум 2 варианта ответа", field="options")
            if not correct_answer or correct_answer not in options:
                raise ValidationError("Выберите правильный вариант из списка", field="correct_answer")
        elif q_type == "short_answer":
            options = []
            if not correct_answer:
                raise ValidationError("Укажите эталонный краткий ответ для автопроверки", field="correct_answer")
        else:
            options = []

        updated = self.repo.update_question(
            question_id,
            {
                "order_index": order_index,
                "question_type": q_type,
                "prompt": prompt,
                "options": options,
                "correct_answer": correct_answer,
                "points": points,
                "explanation": explanation,
            },
        )
        if not updated:
            raise NotFoundError("Задание не найдено")
        return updated

    def delete_question(self, question_id: int) -> None:
        if not self.repo.delete_question(question_id):
            raise NotFoundError("Задание не найдено")

    def submit_attempt(self, variant_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        variant = self.repo.get_variant(variant_id)
        if not variant:
            raise NotFoundError("Вариант не найден")
        if not variant["is_published"]:
            raise ValidationError("Вариант закрыт для прохождения")

        student_name = require_non_empty(payload.get("student_name"), "Имя ученика", "student_name", 120)
        answers = payload.get("answers")
        if not isinstance(answers, dict):
            raise ValidationError("Ответы должны быть переданы в виде словаря {question_id: answer}", field="answers")

        questions = self.repo.list_questions(variant_id)
        if not questions:
            raise ValidationError("В этом варианте пока нет заданий")

        auto_score = 0
        max_score = 0
        has_detailed = False
        breakdown: List[Dict[str, Any]] = []

        for q in questions:
            qid_str = str(q["id"])
            student_ans = answers.get(qid_str, "")
            max_score += q["points"]

            if q["question_type"] == "detailed":
                has_detailed = True
                breakdown.append(
                    {
                        "question_id": q["id"],
                        "order_index": q["order_index"],
                        "question_type": q["question_type"],
                        "prompt": q["prompt"],
                        "student_answer": str(student_ans or ""),
                        "is_correct": None,
                        "earned_points": None,
                        "max_points": q["points"],
                        "correct_answer": q["correct_answer"],
                        "explanation": q["explanation"],
                    }
                )
            else:
                is_correct = _normalize_answer(student_ans) == _normalize_answer(q["correct_answer"])
                earned = q["points"] if is_correct else 0
                auto_score += earned
                breakdown.append(
                    {
                        "question_id": q["id"],
                        "order_index": q["order_index"],
                        "question_type": q["question_type"],
                        "prompt": q["prompt"],
                        "student_answer": str(student_ans or ""),
                        "is_correct": is_correct,
                        "earned_points": earned,
                        "max_points": q["points"],
                        "correct_answer": q["correct_answer"],
                        "explanation": q["explanation"],
                    }
                )

        status = "pending_review" if has_detailed else "completed"
        attempt = self.repo.create_attempt(
            {
                "variant_id": variant_id,
                "student_name": student_name,
                "answers": {str(k): str(v) for k, v in answers.items()},
                "auto_score": auto_score,
                "manual_score": 0,
                "max_score": max_score,
                "status": status,
            }
        )
        attempt["breakdown"] = breakdown
        return attempt

    def list_attempts(self, variant_id: Optional[int] = None, student_name: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.repo.list_attempts(variant_id=variant_id, student_name=student_name)

    def review_attempt(self, attempt_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        attempt = self.repo.get_attempt(attempt_id)
        if not attempt:
            raise NotFoundError("Попытка прохождения не найдена")

        max_manual = max(0, (attempt["max_score"] or 0) - (attempt["auto_score"] or 0))
        manual_score = parse_positive_int(
            payload.get("manual_score"),
            "Баллы за развёрнутую часть",
            default=0,
            minimum=0,
            maximum=max(max_manual, attempt["max_score"] or 100),
        )
        comment = optional_text(payload.get("teacher_comment"), 2000)
        updated = self.repo.review_attempt(attempt_id, manual_score=manual_score, teacher_comment=comment)
        if not updated:
            raise NotFoundError("Попытка прохождения не найдена")
        return updated
