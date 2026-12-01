"""Service for AI Assistant configuration and OpenAI-compatible API tool-calling loop."""

import base64
import json
import mimetypes
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import urllib.error
import urllib.request

from backend.repositories.assistant_repo import AssistantRepository
from backend.services.ai_tools import AIToolExecutor, TOOL_DEFINITIONS, build_system_prompt
from backend.utils.pdf_reader import extract_pdf_text
from backend.utils.validators import ValidationError, optional_text, require_non_empty, validate_url


MAX_TOOL_ROUNDS = 6
DEFAULT_BASE_URL = "https://api.openai.com/v1"


def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "••••"
    return f"{key[:4]}••••{key[-4:]}"


class AssistantService:
    def __init__(self, repo: AssistantRepository, tool_executor: AIToolExecutor) -> None:
        self.repo = repo
        self.tool_executor = tool_executor

    def _effective_settings(self) -> Dict[str, Any]:
        db_cfg = self.repo.get_settings()
        env_key = os.environ.get("REPETITOR_AI_API_KEY", "").strip()
        env_url = os.environ.get("REPETITOR_AI_BASE_URL", "").strip()
        env_model = os.environ.get("REPETITOR_AI_MODEL", "").strip()

        base_url = (db_cfg["base_url"].strip() or env_url or DEFAULT_BASE_URL).rstrip("/")
        env_key_allowed = base_url == (env_url or DEFAULT_BASE_URL).rstrip("/")
        api_key = db_cfg["api_key"].strip() or (env_key if env_key_allowed else "")
        model = db_cfg["model"].strip() or env_model or "gpt-4o-mini"

        return {
            "base_url": base_url,
            "api_key": api_key,
            "model": model,
            "extra_instructions": db_cfg.get("extra_instructions", ""),
            "is_enabled": bool(db_cfg.get("is_enabled", 1)),
            "updated_at": db_cfg.get("updated_at", ""),
        }

    def get_public_settings(self, student_name: str = "Ученик", page_context: str = "") -> Dict[str, Any]:
        cfg = self._effective_settings()
        key = cfg["api_key"]
        return {
            "base_url": cfg["base_url"],
            "model": cfg["model"],
            "extra_instructions": cfg["extra_instructions"],
            "is_enabled": cfg["is_enabled"],
            "has_api_key": bool(key),
            "api_key_hint": _mask_key(key),
            "system_prompt_preview": build_system_prompt(
                student_name or "Ученик", cfg["extra_instructions"], page_context=page_context
            ),
            "available_tools": [t["function"]["name"] for t in TOOL_DEFINITIONS],
        }

    def update_settings(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        if "base_url" in payload:
            updates["base_url"] = validate_url(payload["base_url"], "API Base URL", "base_url").rstrip("/")
        if "model" in payload:
            updates["model"] = require_non_empty(payload["model"], "Модель", "model", 160)
        if "extra_instructions" in payload:
            updates["extra_instructions"] = optional_text(payload["extra_instructions"], 3000)
        if "is_enabled" in payload:
            updates["is_enabled"] = 1 if payload["is_enabled"] else 0
        raw_key = payload.get("api_key")
        new_key = raw_key.strip() if isinstance(raw_key, str) else ""
        if new_key and (len(new_key) > 500 or not all("!" <= ch <= "~" for ch in new_key)):
            raise ValidationError("API-ключ должен состоять из латинских букв, цифр и знаков без пробелов", field="api_key")

        if payload.get("clear_api_key"):
            updates["api_key"] = ""
        elif new_key:
            updates["api_key"] = new_key
        else:
            current = self.repo.get_settings()
            url_changed = "base_url" in updates and updates["base_url"] != current["base_url"].rstrip("/")
            if url_changed and current["api_key"].strip():
                raise ValidationError(
                    "При смене API Base URL введите ключ заново: сохранённый ключ не отправляется на новый адрес",
                    field="api_key",
                )

        self.repo.update_settings(updates)
        return self.get_public_settings()

    def check_connection(self) -> Dict[str, Any]:
        cfg = self._effective_settings()
        is_local = cfg["base_url"].startswith(("http://127.0.0.1", "http://localhost"))
        if not cfg["api_key"] and not is_local:
            raise ValidationError("Сначала сохраните API-ключ", field="api_key")
        response = self._call_chat_api(cfg, [{"role": "user", "content": "Ответь одним словом: готов"}])
        if not isinstance(response, dict) or not response.get("choices"):
            raise ValidationError("Сервер ответил, но не в формате OpenAI Chat Completions", status_code=502)
        return {"ok": True, "model": cfg["model"]}

    def list_messages(self, student_name: str) -> List[Dict[str, Any]]:
        name = require_non_empty(student_name, "Имя ученика", "student_name", 120)
        return self.repo.list_messages(name)

    def clear_messages(self, student_name: str) -> None:
        name = require_non_empty(student_name, "Имя ученика", "student_name", 120)
        self.repo.clear_messages(name)

    def _call_chat_api(
        self,
        cfg: Dict[str, Any],
        messages: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        endpoint = f"{cfg['base_url']}/chat/completions"
        req_body = json.dumps(
            {
                "model": cfg["model"],
                "messages": messages,
                "tools": TOOL_DEFINITIONS,
                "tool_choice": "auto",
            },
            ensure_ascii=False,
        ).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if cfg["api_key"]:
            headers["Authorization"] = f"Bearer {cfg['api_key']}"

        req = urllib.request.Request(endpoint, data=req_body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            try:
                err_json = json.loads(err_body)
                err_msg = err_json.get("error", {}).get("message") or err_body[:240]
            except Exception:
                err_msg = err_body[:240] or str(exc)
            raise ValidationError(
                f"Ошибка API помощника ({exc.code}): {err_msg}",
                status_code=502,
            ) from exc
        except urllib.error.URLError as exc:
            raise ValidationError(
                f"Не удалось подключиться к API помощника ({cfg['base_url']}): {exc.reason}",
                status_code=502,
            ) from exc
        except Exception as exc:
            raise ValidationError(f"Ошибка обмена с API помощника: {exc}", status_code=502) from exc

    def send_message(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        cfg = self._effective_settings()
        if not cfg["is_enabled"]:
            raise ValidationError("ИИ-помощник временно отключён преподавателем", status_code=403)

        is_local = cfg["base_url"].startswith(("http://127.0.0.1", "http://localhost"))
        if not cfg["api_key"] and not is_local:
            raise ValidationError(
                "API-ключ для ИИ-помощника не настроен. Преподаватель может указать ключ и URL в разделе «ИИ-помощник».",
                status_code=400,
                field="api_key",
            )

        student_name = require_non_empty(payload.get("student_name"), "Имя ученика", "student_name", 120)
        user_text = require_non_empty(payload.get("message"), "Сообщение", "message", 4000)
        page_context = optional_text(payload.get("page_context"), 400)

        history = self.repo.list_messages(student_name, limit=16)
        system_prompt = build_system_prompt(student_name, cfg["extra_instructions"], page_context=page_context)

        llm_messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for item in history:
            llm_messages.append({"role": item["role"], "content": item["content"]})
        llm_messages.append({"role": "user", "content": user_text})

        tools_used: List[Dict[str, Any]] = []
        final_reply = ""

        for _ in range(MAX_TOOL_ROUNDS):
            api_resp = self._call_chat_api(cfg, llm_messages)
            choices = api_resp.get("choices") or []
            if not choices:
                raise ValidationError("API помощника вернул пустой ответ", status_code=502)

            assistant_msg = choices[0].get("message") or {}
            tool_calls = assistant_msg.get("tool_calls") or []

            if not tool_calls:
                final_reply = (assistant_msg.get("content") or "").strip()
                break

            llm_messages.append(
                {
                    "role": "assistant",
                    "content": assistant_msg.get("content") or "",
                    "tool_calls": tool_calls,
                }
            )

            for tc in tool_calls:
                fn = tc.get("function") or {}
                fn_name = fn.get("name", "")
                raw_args = fn.get("arguments") or "{}"
                try:
                    parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                except json.JSONDecodeError:
                    parsed_args = {}

                tool_output = self.tool_executor.execute(fn_name, parsed_args, student_name)
                tools_used.append({"name": fn_name, "arguments": parsed_args})
                llm_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id", fn_name),
                        "content": tool_output,
                    }
                )

        if not final_reply:
            final_reply = "Я изучил доступные материалы, но не получил текстового ответа от модели. Попробуйте уточнить вопрос."

        user_saved = self.repo.add_message(student_name, "user", user_text)
        assistant_saved = self.repo.add_message(student_name, "assistant", final_reply, tools_used=tools_used)

        return {
            "user_message": user_saved,
            "assistant_message": assistant_saved,
            "tools_used": tools_used,
        }

    def _run_tool_loop(
        self,
        cfg: Dict[str, Any],
        llm_messages: List[Dict[str, Any]],
        student_name: str,
    ) -> Tuple[str, List[Dict[str, Any]]]:
        tools_used: List[Dict[str, Any]] = []
        final_reply = ""
        for _ in range(MAX_TOOL_ROUNDS):
            api_resp = self._call_chat_api(cfg, llm_messages)
            choices = api_resp.get("choices") or []
            if not choices:
                break
            assistant_msg = choices[0].get("message") or {}
            tool_calls = assistant_msg.get("tool_calls") or []
            if not tool_calls:
                final_reply = (assistant_msg.get("content") or "").strip()
                break

            llm_messages.append(
                {
                    "role": "assistant",
                    "content": assistant_msg.get("content") or "",
                    "tool_calls": tool_calls,
                }
            )
            for tc in tool_calls:
                fn = tc.get("function") or {}
                fn_name = fn.get("name", "")
                raw_args = fn.get("arguments") or "{}"
                try:
                    parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                except json.JSONDecodeError:
                    parsed_args = {}
                tool_output = self.tool_executor.execute(fn_name, parsed_args, student_name)
                tools_used.append({"name": fn_name, "arguments": parsed_args})
                llm_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id", fn_name),
                        "content": tool_output,
                    }
                )
        return final_reply, tools_used

    def _is_ready(self, cfg: Dict[str, Any]) -> bool:
        is_local = cfg["base_url"].startswith(("http://127.0.0.1", "http://localhost"))
        return bool(cfg["is_enabled"] and (cfg["api_key"] or is_local))

    def generate_teacher_message_draft(
        self, student_name: str, student_text: str, raise_on_error: bool = False
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """Generate a private AI draft reply for the teacher using the same lazy-RAG agent."""
        cfg = self._effective_settings()
        if not self._is_ready(cfg):
            if raise_on_error:
                raise ValidationError("API-ключ ИИ-помощника не настроен", field="api_key")
            return "", []

        sys_prompt = (
            build_system_prompt(student_name, cfg["extra_instructions"])
            + "\n\nРЕЖИМ ЧЕРНОВИКА ДЛЯ ПРЕПОДАВАТЕЛЯ:\n"
            "Ты готовишь черновик ответа от имени преподавателя на личное сообщение ученика. "
            "Не упоминай, что ты ИИ или ассистент. Пиши естественно от лица преподавателя, опираясь на найденные учебные материалы."
        )
        llm_messages: List[Dict[str, Any]] = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": student_text},
        ]
        try:
            return self._run_tool_loop(cfg, llm_messages, student_name)
        except Exception:
            if raise_on_error:
                raise
            return "", []

    def generate_homework_review_draft(
        self,
        hw: Dict[str, Any],
        submission: Dict[str, Any],
        submissions_dir: Path,
        raise_on_error: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """Generate a private base grade and comment for the teacher before publishing to the student."""
        cfg = self._effective_settings()
        if not self._is_ready(cfg):
            if raise_on_error:
                raise ValidationError("API-ключ ИИ-помощника не настроен", field="api_key")
            return None

        student_name = submission["student_name"]
        max_score = int(hw.get("max_score") or 10)
        sys_prompt = (
            build_system_prompt(student_name, cfg["extra_instructions"])
            + "\n\nРЕЖИМ ПРОВЕРКИ ДЗ ДЛЯ ПРЕПОДАВАТЕЛЯ:\n"
            "Ты помогаешь преподавателю подготовить базовую проверку домашнего задания ученика. "
            "Ученик не увидит этот черновик напрямую — преподаватель проверит и при необходимости отредактирует его.\n"
            f"Верни СТРОГО валидный JSON-объект вида:\n"
            f'{{"score": <целое число от 0 до {max_score}>, "status": "reviewed" или "needs_revision", "comment": "<конструктивный комментарий от лица преподавателя>"}}'
        )

        # Build multimodal/PDF inspection user message
        pdf_notes: List[str] = []
        content_parts: List[Dict[str, Any]] = []
        for att in submission.get("attachments", []):
            fp = (submissions_dir / att["file_path"]).resolve()
            if not fp.exists():
                continue
            name_lower = att["file_name"].lower()
            if name_lower.endswith(".pdf"):
                extracted = extract_pdf_text(fp, max_chars=6000)
                pdf_notes.append(f"Файл {att['file_name']}:\n{extracted}")
            elif name_lower.endswith((".png", ".jpg", ".jpeg", ".webp")):
                mime, _ = mimetypes.guess_type(att["file_name"])
                b64 = base64.b64encode(fp.read_bytes()[:2 * 1024 * 1024]).decode("ascii")
                content_parts.append(
                    {"type": "image_url", "image_url": {"url": f"data:{mime or 'image/png'};base64,{b64}"}}
                )

        summary_text = (
            f"Задание: {hw['title']} ({hw['subject']})\n"
            f"Максимум баллов: {max_score}\n"
            f"Условие задания:\n{hw['description']}\n\n"
            f"Прикреплённые файлы ученика ({student_name}): "
            f"{', '.join(a['file_name'] for a in submission.get('attachments', []))}\n"
        )
        if pdf_notes:
            summary_text += "\nИзвлечённый текст PDF:\n" + "\n---\n".join(pdf_notes)

        user_content: Any = summary_text
        if content_parts:
            user_content = [{"type": "text", "text": summary_text}] + content_parts

        llm_messages: List[Dict[str, Any]] = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_content},
        ]

        try:
            raw_reply, _ = self._run_tool_loop(cfg, llm_messages, student_name)
        except Exception:
            if raise_on_error:
                raise
            return None

        if not raw_reply:
            return None

        # Extract JSON block from reply
        cleaned = raw_reply.strip()
        json_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        parsed = None
        if json_match:
            try:
                parsed = json.loads(json_match.group(0))
            except json.JSONDecodeError:
                parsed = None

        if isinstance(parsed, dict):
            try:
                score = max(0, min(max_score, int(parsed.get("score", max_score))))
            except (TypeError, ValueError):
                score = max_score
            status = parsed.get("status", "reviewed")
            if status not in ("reviewed", "needs_revision"):
                status = "reviewed"
            comment = str(parsed.get("comment") or "").strip() or raw_reply
            return {"score": score, "status": status, "comment": comment}

        return {"score": max_score, "status": "reviewed", "comment": raw_reply}
