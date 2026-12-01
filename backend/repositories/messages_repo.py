"""Repository for student-to-teacher messages with hidden AI draft replies."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.db.connection import get_connection


def _hydrate_message(row: Any, include_draft: bool) -> Dict[str, Any]:
    item = dict(row)
    if include_draft:
        try:
            item["ai_draft_tools"] = json.loads(item.get("ai_draft_tools_json") or "[]")
        except json.JSONDecodeError:
            item["ai_draft_tools"] = []
    else:
        item.pop("ai_draft_reply", None)
        item.pop("ai_draft_tools_json", None)
    return item


class MessagesRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def create_message(
        self,
        student_name: str,
        student_text: str,
        ai_draft_reply: str = "",
        ai_draft_tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        tools_json = json.dumps(ai_draft_tools or [], ensure_ascii=False)
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO teacher_messages (student_name, student_text, ai_draft_reply, ai_draft_tools_json, status)
                VALUES (?, ?, ?, ?, 'pending')
                """,
                (student_name.strip(), student_text.strip(), ai_draft_reply, tools_json),
            )
            msg_id = cur.lastrowid
        return self.get_message(msg_id, include_draft=True)

    def get_message(self, message_id: int, include_draft: bool = False) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM teacher_messages WHERE id = ?", (message_id,)).fetchone()
            return _hydrate_message(row, include_draft=include_draft) if row else None

    def list_messages(
        self,
        student_name: Optional[str] = None,
        status: Optional[str] = None,
        include_draft: bool = False,
    ) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM teacher_messages WHERE 1=1"
        params: List[Any] = []
        if student_name:
            sql += " AND LOWER(student_name) = LOWER(?)"
            params.append(student_name.strip())
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END, id DESC"
        with get_connection(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
            return [_hydrate_message(r, include_draft=include_draft) for r in rows]

    def set_ai_draft(
        self,
        message_id: int,
        ai_draft_reply: str,
        ai_draft_tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[Dict[str, Any]]:
        tools_json = json.dumps(ai_draft_tools or [], ensure_ascii=False)
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT id FROM teacher_messages WHERE id = ?", (message_id,)).fetchone()
            if not existing:
                return None
            conn.execute(
                "UPDATE teacher_messages SET ai_draft_reply = ?, ai_draft_tools_json = ? WHERE id = ?",
                (ai_draft_reply, tools_json, message_id),
            )
        return self.get_message(message_id, include_draft=True)

    def reply_message(self, message_id: int, teacher_reply: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT id FROM teacher_messages WHERE id = ?", (message_id,)).fetchone()
            if not existing:
                return None
            conn.execute(
                """
                UPDATE teacher_messages
                SET teacher_reply = ?, status = 'replied', replied_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = ?
                """,
                (teacher_reply.strip(), message_id),
            )
        return self.get_message(message_id, include_draft=True)
