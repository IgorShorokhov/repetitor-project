"""Integration tests for AI Assistant API, key masking, lazy-RAG system prompt, and tool-calling loop."""

import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest

from backend.app import create_server
from backend.config import Config
from backend.db.seed import seed_demo_data


class _MockLLMState:
    def __init__(self) -> None:
        self.requests = []


def _start_mock_llm_server():
    state = _MockLLMState()

    class MockLLMHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            state.requests.append({"headers": dict(self.headers), "body": body})

            msgs = body.get("messages", [])
            has_tool_results = [m for m in msgs if m.get("role") == "tool"]

            if len(has_tool_results) == 0:
                # Round 1: request search_archives + list_homeworks
                reply = {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {"name": "search_archives", "arguments": json.dumps({"query": "Логарифм"})},
                                    },
                                    {
                                        "id": "call_2",
                                        "type": "function",
                                        "function": {"name": "list_homeworks", "arguments": json.dumps({"scope": "actual"})},
                                    },
                                ],
                            }
                        }
                    ]
                }
            elif len(has_tool_results) == 2:
                # Round 2: extract archive_id from first tool output and read the PDF
                arch_out = json.loads(has_tool_results[0]["content"])
                archive_id = arch_out["items"][0]["archive_id"]
                reply = {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [
                                    {
                                        "id": "call_3",
                                        "type": "function",
                                        "function": {"name": "read_archive_pdf", "arguments": json.dumps({"archive_id": archive_id})},
                                    }
                                ],
                            }
                        }
                    ]
                }
            else:
                # Round 3: final answer quoting extracted PDF content or structured JSON for HW grading
                pdf_out = json.loads(has_tool_results[-1]["content"])
                sys_content = msgs[0].get("content", "")
                if "РЕЖИМ ПРОВЕРКИ ДЗ" in sys_content:
                    content = json.dumps(
                        {"score": 11, "status": "reviewed", "comment": "Решение в PDF корректное, 11 из 12."},
                        ensure_ascii=False,
                    )
                elif "РЕЖИМ ЧЕРНОВИКА ДЛЯ ПРЕПОДАВАТЕЛЯ" in sys_content:
                    content = "Здравствуйте! Посмотрите конспект №14, там есть формула рационализации."
                else:
                    snippet = "Rationalization Formula" if "Rationalization Formula" in pdf_out.get("content_text", "") else "PDF найден"
                    content = f"Я изучил ваш конспект: внутри есть раздел **{snippet}**."
                reply = {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": content,
                            }
                        }
                    ]
                }

            raw = json.dumps(reply, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), MockLLMHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, state


class AssistantApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        storage = Path(self.tmp_dir.name) / "storage"
        self.config = Config(
            base_dir=Path(__file__).resolve().parent.parent,
            frontend_dir=Path(__file__).resolve().parent.parent / "frontend",
            storage_dir=storage,
            db_path=storage / "assistant_test.db",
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

        self.mock_llm, self.llm_state = _start_mock_llm_server()
        self.llm_url = f"http://127.0.0.1:{self.mock_llm.server_address[1]}/v1"

    def tearDown(self) -> None:
        self.mock_llm.shutdown()
        self.mock_llm.server_close()
        self.server.shutdown()
        self.server.server_close()
        self.tmp_dir.cleanup()

    def _req(self, method: str, path: str, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        hdrs = {}
        raw = None
        if body is not None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = json.loads(resp.read().decode("utf-8"))
        conn.close()
        return resp.status, data

    def test_settings_never_leak_api_key_and_system_prompt_is_lazy(self) -> None:
        st, data = self._req(
            "PATCH",
            "/api/v1/assistant/settings",
            {
                "base_url": self.llm_url,
                "api_key": "sk-secret-token-987654",
                "model": "gpt-4o-mini",
                "extra_instructions": "Отвечай кратко.",
                "is_enabled": True,
            },
        )
        self.assertEqual(st, 200)
        self.assertTrue(data["has_api_key"])
        self.assertNotIn("sk-secret-token-987654", json.dumps(data))

        st_get, s_data = self._req("GET", "/api/v1/assistant/settings?student_name=%D0%98%D0%B2%D0%B0%D0%BD%20%D0%9F%D0%B5%D1%82%D1%80%D0%BE%D0%B2")
        self.assertEqual(st_get, 200)
        self.assertNotIn("sk-secret-token-987654", json.dumps(s_data))
        prompt = s_data["system_prompt_preview"]
        self.assertIn("Иван Петров", prompt)
        self.assertIn("read_archive_pdf", prompt)
        # Ensure materials are NOT dumped into default context upfront
        self.assertNotIn("Rationalization Formula", prompt)
        self.assertNotIn("telemost.yandex.ru/j/84920174528391", prompt)

    def test_key_is_not_reused_for_another_url(self) -> None:
        url = "/api/v1/assistant/settings"
        self._req("PATCH", url, {"base_url": self.llm_url, "api_key": "sk-test-1234"})
        st, data = self._req("PATCH", url, {"base_url": "https://example.com/v1"})
        self.assertEqual(st, 400)
        self.assertEqual(data["error"]["field"], "api_key")
        st, data = self._req("PATCH", url, {"base_url": self.llm_url, "model": "other"})
        self.assertEqual(st, 200)
        st, data = self._req("PATCH", url, {"api_key": "ключ с пробелом"})
        self.assertEqual(st, 400)

    def test_connection_check_uses_saved_key(self) -> None:
        url = "/api/v1/assistant/settings"
        st, _ = self._req("POST", url + "/check")
        self.assertEqual(st, 400)
        self._req("PATCH", url, {"base_url": self.llm_url, "api_key": "sk-check-1234"})
        st, data = self._req("POST", url + "/check")
        self.assertEqual(st, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(self.llm_state.requests[-1]["headers"]["Authorization"], "Bearer sk-check-1234")

    def test_lazy_rag_tool_calling_loop_and_history_persistence(self) -> None:
        self._req(
            "PATCH",
            "/api/v1/assistant/settings",
            {"base_url": self.llm_url, "api_key": "sk-test-1234", "model": "test-model", "is_enabled": True},
        )

        st, res = self._req(
            "POST",
            "/api/v1/assistant/messages",
            {
                "student_name": "Мария Соколова",
                "message": "Что в конспекте по логарифмам?",
                "page_context": "Архив — список PDF-конспектов",
            },
        )
        self.assertEqual(st, 201)
        self.assertIn("Rationalization Formula", res["assistant_message"]["content"])
        used_names = [t["name"] for t in res["tools_used"]]
        self.assertEqual(used_names, ["search_archives", "list_homeworks", "read_archive_pdf"])

        # Verify first LLM call had student identity, current section, + tools, WITHOUT preloaded PDF contents
        first_call = self.llm_state.requests[0]
        self.assertEqual(first_call["headers"].get("Authorization"), "Bearer sk-test-1234")
        sys_msg = first_call["body"]["messages"][0]["content"]
        self.assertIn("Мария Соколова", sys_msg)
        self.assertIn("Архив — список PDF-конспектов", sys_msg)
        self.assertNotIn("Rationalization Formula", sys_msg)
        self.assertEqual(len(first_call["body"]["tools"]), 7)

        # History persisted and can be cleared
        st_hist, hist = self._req("GET", "/api/v1/assistant/messages?student_name=%D0%9C%D0%B0%D1%80%D0%B8%D1%8F%20%D0%A1%D0%BE%D0%BA%D0%BE%D0%BB%D0%BE%D0%B2%D0%B0")
        self.assertEqual(st_hist, 200)
        self.assertEqual(len(hist["items"]), 2)

        st_clr, _ = self._req("DELETE", "/api/v1/assistant/messages?student_name=%D0%9C%D0%B0%D1%80%D0%B8%D1%8F%20%D0%A1%D0%BE%D0%BA%D0%BE%D0%BB%D0%BE%D0%B2%D0%B0")
        self.assertEqual(st_clr, 200)
        _, hist_after = self._req("GET", "/api/v1/assistant/messages?student_name=%D0%9C%D0%B0%D1%80%D0%B8%D1%8F%20%D0%A1%D0%BE%D0%BA%D0%BE%D0%BB%D0%BE%D0%B2%D0%B0")
        self.assertEqual(len(hist_after["items"]), 0)

    def test_messages_hidden_ai_draft_and_teacher_reply(self) -> None:
        self._req(
            "PATCH",
            "/api/v1/assistant/settings",
            {"base_url": self.llm_url, "api_key": "sk-test-1234", "model": "test-model", "is_enabled": True},
        )
        st, created = self._req(
            "POST",
            "/api/v1/messages",
            {"student_name": "Иван Петров", "message": "Подскажите, где формула рационализации?"},
        )
        self.assertEqual(st, 201)
        # Student creation response MUST NOT leak AI draft
        self.assertNotIn("ai_draft_reply", created)

        # Student list MUST NOT leak AI draft
        _, st_msgs = self._req("GET", "/api/v1/messages?role=student&student_name=%D0%98%D0%B2%D0%B0%D0%BD%20%D0%9F%D0%B5%D1%82%D1%80%D0%BE%D0%B2")
        self.assertNotIn("ai_draft_reply", st_msgs["items"][0])

        # Teacher list MUST contain AI draft
        _, t_msgs = self._req("GET", "/api/v1/messages?role=teacher")
        msg_item = next(m for m in t_msgs["items"] if m["id"] == created["id"])
        self.assertIn("формула рационализации", msg_item["ai_draft_reply"])

        # Teacher edits and sends reply -> Student sees ONLY teacher_reply
        st_rep, replied = self._req(
            "PATCH",
            f"/api/v1/messages/{created['id']}/reply",
            {"teacher_reply": "Иван, формула на странице 1 конспекта №14."},
        )
        self.assertEqual(st_rep, 200)
        self.assertEqual(replied["status"], "replied")

        _, st_msgs2 = self._req("GET", "/api/v1/messages?role=student&student_name=%D0%98%D0%B2%D0%B0%D0%BD%20%D0%9F%D0%B5%D1%82%D1%80%D0%BE%D0%B2")
        self.assertEqual(st_msgs2["items"][0]["teacher_reply"], "Иван, формула на странице 1 конспекта №14.")
        self.assertNotIn("ai_draft_reply", st_msgs2["items"][0])

    def test_homework_hidden_ai_base_review(self) -> None:
        self._req(
            "PATCH",
            "/api/v1/assistant/settings",
            {"base_url": self.llm_url, "api_key": "sk-test-1234", "model": "test-model", "is_enabled": True},
        )
        # Upload PDF submission for hw #1
        boundary = "----HwAiBoundary11"
        pdf_bytes = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
        body = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"student_name\"\r\n\r\nДмитрий Волков\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"hw.pdf\"\r\n"
            f"Content-Type: application/pdf\r\n\r\n"
        ).encode("utf-8") + pdf_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("POST", "/api/v1/homeworks/1/submissions", body=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        resp = conn.getresponse()
        sub_created = json.loads(resp.read().decode("utf-8"))
        conn.close()
        self.assertEqual(resp.status, 201)
        # Student MUST NOT receive AI suggestion
        self.assertNotIn("ai_suggested_score", sub_created)
        self.assertNotIn("ai_suggested_comment", sub_created)

        _, hws_student = self._req("GET", "/api/v1/homeworks?student_name=%D0%94%D0%BC%D0%B8%D1%82%D1%80%D0%B8%D0%B9%20%D0%92%D0%BE%D0%BB%D0%BA%D0%BE%D0%B2")
        hw1 = next(h for h in hws_student["actual"] if h["id"] == 1)
        self.assertNotIn("ai_suggested_score", hw1["student_submission"])
        self.assertEqual(hw1["student_submission"]["status"], "submitted")

        # Teacher DOES see AI suggested base grade and comment
        _, subs_teacher = self._req("GET", "/api/v1/submissions")
        t_sub = next(s for s in subs_teacher["items"] if s["id"] == sub_created["id"])
        self.assertEqual(t_sub["ai_suggested_score"], 11)
        self.assertIn("11 из 12", t_sub["ai_suggested_comment"])


if __name__ == "__main__":
    unittest.main()
