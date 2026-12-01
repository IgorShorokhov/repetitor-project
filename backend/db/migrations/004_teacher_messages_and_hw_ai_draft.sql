-- Teacher messages with hidden AI draft + AI suggested base review on homework submissions
-- Version: 004

ALTER TABLE homework_submissions ADD COLUMN ai_suggested_score INTEGER;
ALTER TABLE homework_submissions ADD COLUMN ai_suggested_status TEXT NOT NULL DEFAULT '';
ALTER TABLE homework_submissions ADD COLUMN ai_suggested_comment TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS teacher_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_name TEXT NOT NULL,
    student_text TEXT NOT NULL,
    ai_draft_reply TEXT NOT NULL DEFAULT '',
    ai_draft_tools_json TEXT NOT NULL DEFAULT '[]',
    teacher_reply TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'replied')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    replied_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_teacher_messages_student ON teacher_messages(student_name, id DESC);
