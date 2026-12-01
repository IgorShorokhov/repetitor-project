"""Repository for homeworks and student submissions."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.db.connection import get_connection


def _hydrate_submission(row: Any) -> Dict[str, Any]:
    item = dict(row)
    raw_att = item.get("attachments_json") or "[]"
    try:
        attachments = json.loads(raw_att)
    except json.JSONDecodeError:
        attachments = []
    if not attachments and item.get("file_name") and item.get("file_path"):
        attachments = [
            {
                "file_name": item["file_name"],
                "file_path": item["file_path"],
                "file_size": item.get("file_size", 0),
            }
        ]
    item["attachments"] = attachments
    return item


class HomeworksRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def list_homeworks(self) -> List[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM homeworks ORDER BY is_archived ASC, due_at ASC, id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_homework(self, hw_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM homeworks WHERE id = ?", (hw_id,)).fetchone()
            return dict(row) if row else None

    def create_homework(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO homeworks (title, subject, description, due_at, max_score, attachment_note, is_archived)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["title"],
                    data["subject"],
                    data["description"],
                    data["due_at"],
                    data["max_score"],
                    data["attachment_note"],
                    int(bool(data.get("is_archived", False))),
                ),
            )
            row = conn.execute("SELECT * FROM homeworks WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def update_homework(self, hw_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT * FROM homeworks WHERE id = ?", (hw_id,)).fetchone()
            if not existing:
                return None
            if updates:
                columns = ", ".join(f"{k} = ?" for k in updates.keys())
                values = list(updates.values()) + [hw_id]
                conn.execute(f"UPDATE homeworks SET {columns} WHERE id = ?", values)
            row = conn.execute("SELECT * FROM homeworks WHERE id = ?", (hw_id,)).fetchone()
            return dict(row)

    def delete_homework(self, hw_id: int) -> List[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            subs = conn.execute(
                "SELECT * FROM homework_submissions WHERE homework_id = ?", (hw_id,)
            ).fetchall()
            cur = conn.execute("DELETE FROM homeworks WHERE id = ?", (hw_id,))
            if cur.rowcount == 0:
                return []
            return [_hydrate_submission(s) for s in subs]

    def list_submissions(
        self,
        homework_id: Optional[int] = None,
        student_name: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT s.*, h.title AS homework_title, h.subject AS homework_subject, h.max_score AS homework_max_score
            FROM homework_submissions s
            JOIN homeworks h ON h.id = s.homework_id
            WHERE 1=1
        """
        params: List[Any] = []
        if homework_id is not None:
            sql += " AND s.homework_id = ?"
            params.append(homework_id)
        if student_name:
            sql += " AND LOWER(s.student_name) = LOWER(?)"
            params.append(student_name)
        if status:
            sql += " AND s.status = ?"
            params.append(status)
        sql += " ORDER BY s.submitted_at DESC, s.id DESC"
        with get_connection(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
            return [_hydrate_submission(r) for r in rows]

    def get_submission(self, submission_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT s.*, h.title AS homework_title, h.subject AS homework_subject, h.max_score AS homework_max_score
                FROM homework_submissions s
                JOIN homeworks h ON h.id = s.homework_id
                WHERE s.id = ?
                """,
                (submission_id,),
            ).fetchone()
            return _hydrate_submission(row) if row else None

    def create_submission(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO homework_submissions (homework_id, student_name, answer_text, file_name, file_path, file_size, attachments_json, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'submitted')
                """,
                (
                    data["homework_id"],
                    data["student_name"],
                    data["answer_text"],
                    data["file_name"],
                    data["file_path"],
                    data["file_size"],
                    json.dumps(data.get("attachments", []), ensure_ascii=False),
                ),
            )
            sub_id = cur.lastrowid
        return self.get_submission(sub_id)

    def review_submission(
        self,
        submission_id: int,
        status: str,
        score: Optional[int],
        teacher_comment: str,
    ) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute(
                "SELECT id FROM homework_submissions WHERE id = ?", (submission_id,)
            ).fetchone()
            if not existing:
                return None
            conn.execute(
                """
                UPDATE homework_submissions
                SET status = ?, score = ?, teacher_comment = ?, reviewed_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = ?
                """,
                (status, score, teacher_comment, submission_id),
            )
        return self.get_submission(submission_id)

    def set_ai_review_draft(
        self,
        submission_id: int,
        suggested_score: Optional[int],
        suggested_status: str,
        suggested_comment: str,
    ) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute(
                "SELECT id FROM homework_submissions WHERE id = ?", (submission_id,)
            ).fetchone()
            if not existing:
                return None
            conn.execute(
                """
                UPDATE homework_submissions
                SET ai_suggested_score = ?, ai_suggested_status = ?, ai_suggested_comment = ?
                WHERE id = ?
                """,
                (suggested_score, suggested_status, suggested_comment, submission_id),
            )
        return self.get_submission(submission_id)
