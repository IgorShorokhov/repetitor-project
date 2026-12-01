"""Repository for PDF lesson archives."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.db.connection import get_connection


class ArchivesRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def list_all(self, subject: Optional[str] = None, query: Optional[str] = None) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM lesson_archives WHERE 1=1"
        params: List[Any] = []
        if subject:
            sql += " AND subject = ?"
            params.append(subject)
        if query:
            sql += " AND (LOWER(title) LIKE ? OR LOWER(summary) LIKE ? OR LOWER(subject) LIKE ?)"
            pattern = f"%{query.lower()}%"
            params.extend([pattern, pattern, pattern])
        sql += " ORDER BY lesson_date DESC, id DESC"
        with get_connection(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_by_id(self, archive_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM lesson_archives WHERE id = ?", (archive_id,)).fetchone()
            return dict(row) if row else None

    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO lesson_archives (title, subject, lesson_date, summary, file_name, file_path, file_size, page_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["title"],
                    data["subject"],
                    data["lesson_date"],
                    data["summary"],
                    data["file_name"],
                    data["file_path"],
                    data["file_size"],
                    data["page_count"],
                ),
            )
            row = conn.execute("SELECT * FROM lesson_archives WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def update(self, archive_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT * FROM lesson_archives WHERE id = ?", (archive_id,)).fetchone()
            if not existing:
                return None
            if updates:
                columns = ", ".join(f"{k} = ?" for k in updates.keys())
                values = list(updates.values()) + [archive_id]
                conn.execute(f"UPDATE lesson_archives SET {columns} WHERE id = ?", values)
            row = conn.execute("SELECT * FROM lesson_archives WHERE id = ?", (archive_id,)).fetchone()
            return dict(row)

    def delete(self, archive_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT * FROM lesson_archives WHERE id = ?", (archive_id,)).fetchone()
            if not existing:
                return None
            conn.execute("DELETE FROM lesson_archives WHERE id = ?", (archive_id,))
            return dict(existing)
