"""Repository for online lessons and Telemost links."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.db.connection import get_connection


class LessonsRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def list_all(self) -> List[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM lessons
                ORDER BY
                    CASE status WHEN 'live' THEN 0 WHEN 'upcoming' THEN 1 ELSE 2 END,
                    scheduled_at ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_by_id(self, lesson_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
            return dict(row) if row else None

    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            if data["status"] == "live":
                conn.execute("UPDATE lessons SET status = 'finished' WHERE status = 'live'")
            cur = conn.execute(
                """
                INSERT INTO lessons (subject, topic, teacher_name, telemost_url, scheduled_at, duration_min, status, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["subject"],
                    data["topic"],
                    data["teacher_name"],
                    data["telemost_url"],
                    data["scheduled_at"],
                    data["duration_min"],
                    data["status"],
                    data["notes"],
                ),
            )
            row = conn.execute("SELECT * FROM lessons WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def update(self, lesson_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not updates:
            return self.get_by_id(lesson_id)
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
            if not existing:
                return None
            if updates.get("status") == "live":
                conn.execute(
                    "UPDATE lessons SET status = 'finished' WHERE status = 'live' AND id != ?",
                    (lesson_id,),
                )
            columns = ", ".join(f"{k} = ?" for k in updates.keys())
            values = list(updates.values()) + [lesson_id]
            conn.execute(
                f"UPDATE lessons SET {columns}, updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?",
                values,
            )
            row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
            return dict(row)

    def delete(self, lesson_id: int) -> bool:
        with get_connection(self.db_path) as conn:
            cur = conn.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
            return cur.rowcount > 0
