"""Repository for practice exams (ОГЭ/ЕГЭ/Проверочная), questions, and attempts."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.db.connection import get_connection


class ExamsRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def list_variants(self, published_only: bool = False, exam_type: Optional[str] = None) -> List[Dict[str, Any]]:
        sql = """
            SELECT v.*,
                (SELECT COUNT(*) FROM exam_questions q WHERE q.variant_id = v.id) AS question_count,
                (SELECT COALESCE(SUM(q.points), 0) FROM exam_questions q WHERE q.variant_id = v.id) AS total_points,
                (SELECT COUNT(*) FROM exam_attempts a WHERE a.variant_id = v.id) AS attempt_count
            FROM exam_variants v
            WHERE 1=1
        """
        params: List[Any] = []
        if published_only:
            sql += " AND v.is_published = 1"
        if exam_type:
            sql += " AND v.exam_type = ?"
            params.append(exam_type)
        sql += " ORDER BY v.created_at ASC, v.id ASC"
        with get_connection(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_variant(self, variant_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT v.*,
                    (SELECT COUNT(*) FROM exam_questions q WHERE q.variant_id = v.id) AS question_count,
                    (SELECT COALESCE(SUM(q.points), 0) FROM exam_questions q WHERE q.variant_id = v.id) AS total_points
                FROM exam_variants v WHERE v.id = ?
                """,
                (variant_id,),
            ).fetchone()
            return dict(row) if row else None

    def list_questions(self, variant_id: int) -> List[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM exam_questions WHERE variant_id = ? ORDER BY order_index ASC, id ASC",
                (variant_id,),
            ).fetchall()
            result = []
            for r in rows:
                item = dict(r)
                try:
                    item["options"] = json.loads(item.get("options_json") or "[]")
                except json.JSONDecodeError:
                    item["options"] = []
                result.append(item)
            return result

    def create_variant(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO exam_variants (title, exam_type, subject, description, duration_min, is_published)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    data["title"],
                    data["exam_type"],
                    data["subject"],
                    data["description"],
                    data["duration_min"],
                    int(bool(data.get("is_published", True))),
                ),
            )
            variant_id = cur.lastrowid
        return self.get_variant(variant_id)

    def update_variant(self, variant_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT id FROM exam_variants WHERE id = ?", (variant_id,)).fetchone()
            if not existing:
                return None
            if updates:
                columns = ", ".join(f"{k} = ?" for k in updates.keys())
                values = list(updates.values()) + [variant_id]
                conn.execute(f"UPDATE exam_variants SET {columns} WHERE id = ?", values)
        return self.get_variant(variant_id)

    def delete_variant(self, variant_id: int) -> bool:
        with get_connection(self.db_path) as conn:
            cur = conn.execute("DELETE FROM exam_variants WHERE id = ?", (variant_id,))
            return cur.rowcount > 0

    def add_question(self, variant_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            max_order = conn.execute(
                "SELECT COALESCE(MAX(order_index), 0) FROM exam_questions WHERE variant_id = ?",
                (variant_id,),
            ).fetchone()[0]
            order_index = data.get("order_index") or (max_order + 1)
            cur = conn.execute(
                """
                INSERT INTO exam_questions (variant_id, order_index, question_type, prompt, options_json, correct_answer, points, explanation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    variant_id,
                    order_index,
                    data["question_type"],
                    data["prompt"],
                    json.dumps(data.get("options", []), ensure_ascii=False),
                    data["correct_answer"],
                    data["points"],
                    data["explanation"],
                ),
            )
            row = conn.execute("SELECT * FROM exam_questions WHERE id = ?", (cur.lastrowid,)).fetchone()
            item = dict(row)
            item["options"] = json.loads(item["options_json"])
            return item

    def get_question(self, question_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM exam_questions WHERE id = ?", (question_id,)).fetchone()
            if not row:
                return None
            item = dict(row)
            item["options"] = json.loads(item.get("options_json") or "[]")
            return item

    def update_question(self, question_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT id FROM exam_questions WHERE id = ?", (question_id,)).fetchone()
            if not existing:
                return None
            db_updates = dict(updates)
            if "options" in db_updates:
                db_updates["options_json"] = json.dumps(db_updates.pop("options"), ensure_ascii=False)
            if db_updates:
                columns = ", ".join(f"{k} = ?" for k in db_updates.keys())
                values = list(db_updates.values()) + [question_id]
                conn.execute(f"UPDATE exam_questions SET {columns} WHERE id = ?", values)
        return self.get_question(question_id)

    def delete_question(self, question_id: int) -> bool:
        with get_connection(self.db_path) as conn:
            cur = conn.execute("DELETE FROM exam_questions WHERE id = ?", (question_id,))
            return cur.rowcount > 0

    def create_attempt(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO exam_attempts (variant_id, student_name, answers_json, auto_score, manual_score, max_score, status, teacher_comment)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["variant_id"],
                    data["student_name"],
                    json.dumps(data["answers"], ensure_ascii=False),
                    data["auto_score"],
                    data.get("manual_score", 0),
                    data["max_score"],
                    data["status"],
                    data.get("teacher_comment", ""),
                ),
            )
            attempt_id = cur.lastrowid
        return self.get_attempt(attempt_id)

    def get_attempt(self, attempt_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT a.*, v.title AS variant_title, v.exam_type, v.subject
                FROM exam_attempts a
                JOIN exam_variants v ON v.id = a.variant_id
                WHERE a.id = ?
                """,
                (attempt_id,),
            ).fetchone()
            if not row:
                return None
            item = dict(row)
            item["answers"] = json.loads(item.get("answers_json") or "{}")
            item["total_score"] = (item["auto_score"] or 0) + (item["manual_score"] or 0)
            return item

    def list_attempts(
        self, variant_id: Optional[int] = None, student_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT a.*, v.title AS variant_title, v.exam_type, v.subject
            FROM exam_attempts a
            JOIN exam_variants v ON v.id = a.variant_id
            WHERE 1=1
        """
        params: List[Any] = []
        if variant_id is not None:
            sql += " AND a.variant_id = ?"
            params.append(variant_id)
        if student_name:
            sql += " AND LOWER(a.student_name) = LOWER(?)"
            params.append(student_name)
        sql += " ORDER BY a.submitted_at DESC, a.id DESC"
        with get_connection(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
            result = []
            for r in rows:
                item = dict(r)
                item["answers"] = json.loads(item.get("answers_json") or "{}")
                item["total_score"] = (item["auto_score"] or 0) + (item["manual_score"] or 0)
                result.append(item)
            return result

    def review_attempt(
        self, attempt_id: int, manual_score: int, teacher_comment: str
    ) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT id FROM exam_attempts WHERE id = ?", (attempt_id,)).fetchone()
            if not existing:
                return None
            conn.execute(
                """
                UPDATE exam_attempts
                SET manual_score = ?, teacher_comment = ?, status = 'reviewed'
                WHERE id = ?
                """,
                (manual_score, teacher_comment, attempt_id),
            )
        return self.get_attempt(attempt_id)
