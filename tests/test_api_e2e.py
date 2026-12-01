"""Extensive end-to-end HTTP API integration tests covering all endpoints, validations, and file storage."""

from datetime import datetime, timedelta
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

from backend.app import create_server
from backend.config import Config
from backend.db.seed import seed_demo_data


PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x00IEND\xaeB`\x82"
PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


class ApiE2ETestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        storage = Path(self.tmp_dir.name) / "storage"
        self.config = Config(
            base_dir=Path(__file__).resolve().parent.parent,
            frontend_dir=Path(__file__).resolve().parent.parent / "frontend",
            storage_dir=storage,
            db_path=storage / "test.db",
            archives_dir=storage / "uploads" / "archives",
            submissions_dir=storage / "uploads" / "submissions",
            host="127.0.0.1",
            port=0,
            max_upload_bytes=10 * 1024 * 1024,
        )
        seed_demo_data(self.config, force=True)
        self.server, _ = create_server(self.config)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp_dir.cleanup()

    def _req(self, method: str, path: str, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        hdrs = dict(headers or {})
        raw_body = body
        if isinstance(body, dict):
            raw_body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        conn.request(method, path, body=raw_body, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, dict(resp.getheaders()), data

    def _multipart(self, fields: dict, files: list):
        boundary = "----E2ETestBoundary987654"
        parts = []
        for k, v in fields.items():
            parts.append(
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8")
            )
        for field_name, filename, content_type, data in files:
            parts.append(
                (
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field_name}\"; filename=\"{filename}\"\r\n"
                    f"Content-Type: {content_type}\r\n\r\n"
                ).encode("utf-8")
                + data
                + b"\r\n"
            )
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        return b"".join(parts), {"Content-Type": f"multipart/form-data; boundary={boundary}"}

    def test_health_static_assets_and_security_guards(self) -> None:
        status, _, data = self._req("GET", "/api/v1/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)["status"], "ok")

        for asset in ["/", "/styles/tokens.css", "/styles/components.css", "/src/main.js", "/src/utils/markdown.js"]:
            st, _, raw = self._req("GET", asset)
            self.assertEqual(st, 200, f"Asset {asset} failed")
            self.assertGreater(len(raw), 50)
            if asset == "/":
                self.assertIn(b"Online Education", raw)

        st_404, _, _ = self._req("GET", "/api/v1/nonexistent")
        self.assertEqual(st_404, 404)

        # Path traversal attempt must not leak backend files
        st_trav, _, raw_trav = self._req("GET", "/../manage.py")
        self.assertIn(st_trav, (403, 404))
        self.assertNotIn(b"cmd_runserver", raw_trav)

    def test_lessons_telemost_full_crud_and_validation(self) -> None:
        st, _, data = self._req("GET", "/api/v1/lessons")
        self.assertEqual(st, 200)
        parsed = json.loads(data)
        self.assertEqual(parsed["current"]["status"], "live")

        # Invalid URL rejected
        st_bad, _, _ = self._req(
            "POST",
            "/api/v1/lessons",
            {"subject": "Физика", "topic": "Оптика", "telemost_url": "bad-link", "scheduled_at": "2026-12-05T18:00"},
        )
        self.assertEqual(st_bad, 400)

        # Create live lesson -> demotes old live to finished
        st_c, _, created_raw = self._req(
            "POST",
            "/api/v1/lessons",
            {
                "subject": "Информатика (ЕГЭ)",
                "topic": "Динамическое программирование",
                "telemost_url": "https://telemost.yandex.ru/j/999888777",
                "scheduled_at": "2026-12-05T18:00",
                "status": "live",
            },
        )
        self.assertEqual(st_c, 201)
        created = json.loads(created_raw)

        # Update topic and notes
        st_u, _, upd_raw = self._req(
            "PATCH",
            f"/api/v1/lessons/{created['id']}",
            {"topic": "Динамическое программирование (обновлено)", "duration_min": 90},
        )
        self.assertEqual(st_u, 200)
        self.assertEqual(json.loads(upd_raw)["duration_min"], 90)

        _, _, list_raw = self._req("GET", "/api/v1/lessons")
        lessons = json.loads(list_raw)
        self.assertEqual(lessons["current"]["id"], created["id"])
        self.assertEqual(sum(1 for l in lessons["items"] if l["status"] == "live"), 1)

        # Delete
        st_d, _, _ = self._req("DELETE", f"/api/v1/lessons/{created['id']}")
        self.assertEqual(st_d, 200)
        st_d2, _, _ = self._req("DELETE", f"/api/v1/lessons/{created['id']}")
        self.assertEqual(st_d2, 404)

    def test_pdf_archive_upload_filter_serve_and_cleanup(self) -> None:
        # Reject non-PDF payload disguised as .pdf
        bad_body, bad_hdrs = self._multipart(
            {"title": "Фейк", "subject": "Физика", "lesson_date": "2026-11-30"},
            [("file", "fake.pdf", "application/pdf", b"PLAIN TEXT NOT PDF")],
        )
        st_bad, _, _ = self._req("POST", "/api/v1/archives", body=bad_body, headers=bad_hdrs)
        self.assertEqual(st_bad, 400)

        # Valid PDF upload
        body, hdrs = self._multipart(
            {"title": "Конспект по оптике", "subject": "Физика (ОГЭ)", "lesson_date": "2026-11-30", "page_count": "4"},
            [("file", "optics.pdf", "application/pdf", PDF_BYTES)],
        )
        st, _, created_raw = self._req("POST", "/api/v1/archives", body=body, headers=hdrs)
        self.assertEqual(st, 201)
        created = json.loads(created_raw)

        # Filter by subject & search query
        _, _, f_raw = self._req("GET", "/api/v1/archives?q=%D0%BE%D0%BF%D1%82%D0%B8%D0%BA%D0%B5")
        self.assertEqual(len(json.loads(f_raw)["items"]), 1)

        # Inline vs attachment download headers
        st_in, h_in, served = self._req("GET", f"/api/v1/files/archives/{created['id']}")
        self.assertEqual(st_in, 200)
        self.assertEqual(h_in.get("Content-Type"), "application/pdf")
        self.assertIn("inline", h_in.get("Content-Disposition", ""))
        self.assertEqual(served, PDF_BYTES)

        st_dl, h_dl, _ = self._req("GET", f"/api/v1/files/archives/{created['id']}?download=1")
        self.assertEqual(st_dl, 200)
        self.assertIn("attachment", h_dl.get("Content-Disposition", ""))

        # Delete removes file from disk
        disk_file = self.config.archives_dir / created["file_path"]
        self.assertTrue(disk_file.exists())

        # Update metadata via JSON PATCH
        st_u1, _, u1_raw = self._req(
            "PATCH",
            f"/api/v1/archives/{created['id']}",
            {"title": "Конспект по оптике (ред. 2)", "page_count": 7},
        )
        self.assertEqual(st_u1, 200)
        self.assertEqual(json.loads(u1_raw)["page_count"], 7)

        # Replace PDF file via multipart PATCH -> old file removed
        new_pdf = b"%PDF-1.4\n2 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
        rep_body, rep_hdrs = self._multipart(
            {"title": "Конспект по оптике (финал)"},
            [("file", "optics_v2.pdf", "application/pdf", new_pdf)],
        )
        st_u2, _, u2_raw = self._req("PATCH", f"/api/v1/archives/{created['id']}", body=rep_body, headers=rep_hdrs)
        self.assertEqual(st_u2, 200)
        u2 = json.loads(u2_raw)
        self.assertFalse(disk_file.exists())
        new_disk_file = self.config.archives_dir / u2["file_path"]
        self.assertTrue(new_disk_file.exists())

        st_del, _, _ = self._req("DELETE", f"/api/v1/archives/{created['id']}")
        self.assertEqual(st_del, 200)
        self.assertFalse(new_disk_file.exists())

    def test_homework_strict_photo_pdf_only_rejects_markdown_and_text(self) -> None:
        future_due = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%dT20:00")
        _, _, hw_raw = self._req(
            "POST",
            "/api/v1/homeworks",
            {
                "title": "ДЗ №20: Строгая сдача",
                "subject": "Математика",
                "description": "Решите задачи и сфотографируйте тетрадь.",
                "due_at": future_due,
                "max_score": 10,
            },
        )
        hw = json.loads(hw_raw)

        # 1. Reject text/markdown JSON submission
        st_md, _, err_md = self._req(
            "POST",
            f"/api/v1/homeworks/{hw['id']}/submissions",
            {"student_name": "Алексей", "answer_text": "## Ответ\n**42**"},
        )
        self.assertEqual(st_md, 400)
        self.assertIn("не принимается", json.loads(err_md)["error"]["message"])

        # 2. Reject multipart submission with no files
        empty_body, empty_hdrs = self._multipart({"student_name": "Алексей"}, [])
        st_nofile, _, _ = self._req("POST", f"/api/v1/homeworks/{hw['id']}/submissions", body=empty_body, headers=empty_hdrs)
        self.assertEqual(st_nofile, 400)

        # 3. Reject markdown text even if a file is attached
        mix_body, mix_hdrs = self._multipart(
            {"student_name": "Алексей", "answer_text": "Текст"},
            [("files", "photo.png", "image/png", PNG_BYTES)],
        )
        st_mix, _, _ = self._req("POST", f"/api/v1/homeworks/{hw['id']}/submissions", body=mix_body, headers=mix_hdrs)
        self.assertEqual(st_mix, 400)

        # 4. Reject disallowed file extension (.txt)
        txt_body, txt_hdrs = self._multipart(
            {"student_name": "Алексей"},
            [("files", "notes.txt", "text/plain", b"hello")],
        )
        st_txt, _, _ = self._req("POST", f"/api/v1/homeworks/{hw['id']}/submissions", body=txt_body, headers=txt_hdrs)
        self.assertEqual(st_txt, 400)

        # 5. Accept multiple photos + PDF
        ok_body, ok_hdrs = self._multipart(
            {"student_name": "Алексей Смирнов"},
            [
                ("files", "page1.png", "image/png", PNG_BYTES),
                ("files", "scan.pdf", "application/pdf", PDF_BYTES),
            ],
        )
        st_ok, _, sub_raw = self._req("POST", f"/api/v1/homeworks/{hw['id']}/submissions", body=ok_body, headers=ok_hdrs)
        self.assertEqual(st_ok, 201)
        sub = json.loads(sub_raw)
        self.assertEqual(sub["answer_text"], "")
        self.assertEqual(len(sub["attachments"]), 2)

        st_f0, _, f0 = self._req("GET", f"/api/v1/files/submissions/{sub['id']}/0")
        st_f1, _, f1 = self._req("GET", f"/api/v1/files/submissions/{sub['id']}/1")
        self.assertEqual((st_f0, f0), (200, PNG_BYTES))
        self.assertEqual((st_f1, f1), (200, PDF_BYTES))

        # 6. Teacher review validation (reject score > max_score) & valid review
        st_bad_score, _, _ = self._req(
            "PATCH",
            f"/api/v1/submissions/{sub['id']}/review",
            {"status": "reviewed", "score": 999},
        )
        self.assertEqual(st_bad_score, 400)

        st_rev, _, rev_raw = self._req(
            "PATCH",
            f"/api/v1/submissions/{sub['id']}/review",
            {"status": "needs_revision", "score": 6, "teacher_comment": "Дорешайте пункт б)"},
        )
        self.assertEqual(st_rev, 200)
        self.assertEqual(json.loads(rev_raw)["status"], "needs_revision")

        # 7. Archive toggle and homework deletion cleanup
        st_arch, _, arch_raw = self._req("PATCH", f"/api/v1/homeworks/{hw['id']}", {"is_archived": True})
        self.assertEqual(st_arch, 200)
        self.assertFalse(json.loads(arch_raw)["is_actual"])

        att_paths = [self.config.submissions_dir / a["file_path"] for a in sub["attachments"]]
        self.assertTrue(all(p.exists() for p in att_paths))
        self._req("DELETE", f"/api/v1/homeworks/{hw['id']}")
        self.assertTrue(all(not p.exists() for p in att_paths))

    def test_exam_chronological_order_visibility_autograde_and_review(self) -> None:
        # Chronological list of published variants
        _, _, list_raw = self._req("GET", "/api/v1/exams?role=student")
        items = json.loads(list_raw)["items"]
        self.assertEqual([i["id"] for i in items], sorted(i["id"] for i in items))

        # Create unpublished variant -> hidden from student, visible to teacher
        st_v, _, v_raw = self._req(
            "POST",
            "/api/v1/exams",
            {
                "title": "Скрытая проверочная",
                "exam_type": "Проверочная",
                "subject": "Математика",
                "duration_min": 25,
                "is_published": False,
            },
        )
        self.assertEqual(st_v, 201)
        variant = json.loads(v_raw)

        st_hidden, _, _ = self._req("GET", f"/api/v1/exams/{variant['id']}?role=student")
        self.assertEqual(st_hidden, 404)
        st_teacher, _, _ = self._req("GET", f"/api/v1/exams/{variant['id']}?role=teacher")
        self.assertEqual(st_teacher, 200)

        # Publish variant and add all 3 question types
        self._req("PATCH", f"/api/v1/exams/{variant['id']}", {"is_published": True})

        q1 = json.loads(
            self._req(
                "POST",
                f"/api/v1/exams/{variant['id']}/questions",
                {"question_type": "short_answer", "prompt": "0.1 + 0.2 = ?", "correct_answer": "0.3", "points": 2},
            )[2]
        )
        q2 = json.loads(
            self._req(
                "POST",
                f"/api/v1/exams/{variant['id']}/questions",
                {
                    "question_type": "single_choice",
                    "prompt": "Выберите простое число",
                    "options": ["4", "9", "11"],
                    "correct_answer": "11",
                    "points": 1,
                },
            )[2]
        )
        q3 = json.loads(
            self._req(
                "POST",
                f"/api/v1/exams/{variant['id']}/questions",
                {"question_type": "detailed", "prompt": "Докажите теорему", "correct_answer": "Критерий", "points": 3},
            )[2]
        )

        # Teacher edits question q1 (change prompt, correct_answer, points)
        st_q_upd, _, q_upd_raw = self._req(
            "PATCH",
            f"/api/v1/questions/{q1['id']}",
            {"prompt": "0.2 + 0.3 = ?", "correct_answer": "0.5", "points": 3, "explanation": "Сложение дробей"},
        )
        self.assertEqual(st_q_upd, 200)
        q1_upd = json.loads(q_upd_raw)
        self.assertEqual(q1_upd["correct_answer"], "0.5")
        self.assertEqual(q1_upd["points"], 3)

        # Student submits with comma decimal "0,5" -> normalized to match "0.5"
        st_att, _, att_raw = self._req(
            "POST",
            f"/api/v1/exams/{variant['id']}/attempts",
            {
                "student_name": "Ольга Кузнецова",
                "answers": {str(q1["id"]): "0,5", str(q2["id"]): "11", str(q3["id"]): "Доказательство в 3 шага"},
            },
        )
        self.assertEqual(st_att, 201)
        attempt = json.loads(att_raw)
        self.assertEqual(attempt["auto_score"], 4)
        self.assertEqual(attempt["max_score"], 7)
        self.assertEqual(attempt["status"], "pending_review")

        # Teacher awards manual score for q3
        st_rev, _, rev_raw = self._req(
            "PATCH",
            f"/api/v1/attempts/{attempt['id']}/review",
            {"manual_score": 3, "teacher_comment": "Полный балл"},
        )
        self.assertEqual(st_rev, 200)
        reviewed = json.loads(rev_raw)
        self.assertEqual(reviewed["total_score"], 7)
        self.assertEqual(reviewed["status"], "reviewed")


if __name__ == "__main__":
    unittest.main()
