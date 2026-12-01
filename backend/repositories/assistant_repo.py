"""Repository for AI assistant settings and per-student chat messages."""

import json
from pathlib import Path
from typing import Any, Dict, List

from backend.db.connection import get_connection


class AssistantRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def get_settings(self) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
            if not row:
                conn.execute("INSERT OR IGNORE INTO ai_settings (id) VALUES (1)")
                row = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
            return dict(row)

    def update_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            conn.execute("INSERT OR IGNORE INTO ai_settings (id) VALUES (1)")
            if updates:
                columns = ", ".join(f"{k} = ?" for k in updates.keys())
                values = list(updates.values())
                conn.execute(
                    f"UPDATE ai_settings SET {columns}, updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = 1",
                    values,
                )
        return self.get_settings()

    def list_messages(self, student_name: str, limit: int = 50) -> List[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM ai_messages
                    WHERE LOWER(student_name) = LOWER(?)
                    ORDER BY id DESC
                    LIMIT ?
                ) sub ORDER BY id ASC
                """,
                (student_name.strip(), limit),
            ).fetchall()
            result = []
            for r in rows:
                item = dict(r)
                try:
                    item["tools_used"] = json.loads(item.get("tools_used_json") or "[]")
                except json.JSONDecodeError:
                    item["tools_used"] = []
                result.append(item)
            return result

    def add_message(self, student_name: str, role: str, content: str, tools_used: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        tools_json = json.dumps(tools_used or [], ensure_ascii=False)
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO ai_messages (student_name, role, content, tools_used_json)
                VALUES (?, ?, ?, ?)
                """,
                (student_name.strip(), role, content, tools_json),
            )
            row = conn.execute("SELECT * FROM ai_messages WHERE id = ?", (cur.lastrowid,)).fetchone()
            item = dict(row)
            item["tools_used"] = json.loads(item["tools_used_json"])
            return item

    def clear_messages(self, student_name: str) -> None:
        with get_connection(self.db_path) as conn:
            conn.execute("DELETE FROM ai_messages WHERE LOWER(student_name) = LOWER(?)", (student_name.strip(),))
