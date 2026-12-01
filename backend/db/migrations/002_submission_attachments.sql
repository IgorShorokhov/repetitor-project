-- Add multi-attachment JSON column to homework_submissions
-- Version: 002

ALTER TABLE homework_submissions ADD COLUMN attachments_json TEXT NOT NULL DEFAULT '[]';
