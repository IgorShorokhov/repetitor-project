"""HTTP server, API composition root, and static frontend host."""

from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import traceback
from typing import Any, Tuple

from backend.api.archives import register_archive_routes
from backend.api.assistant import register_assistant_routes
from backend.api.exams import register_exam_routes
from backend.api.health import register_health_routes
from backend.api.homeworks import register_homework_routes
from backend.api.lessons import register_lesson_routes
from backend.api.messages import register_message_routes
from backend.config import Config
from backend.db.connection import init_db
from backend.repositories.archives_repo import ArchivesRepository
from backend.repositories.assistant_repo import AssistantRepository
from backend.repositories.exams_repo import ExamsRepository
from backend.repositories.homeworks_repo import HomeworksRepository
from backend.repositories.lessons_repo import LessonsRepository
from backend.repositories.messages_repo import MessagesRepository
from backend.router import FileResponse, JsonResponse, RequestContext, Router
from backend.services.ai_tools import AIToolExecutor
from backend.services.archive_service import ArchiveService
from backend.services.assistant_service import AssistantService
from backend.services.exam_service import ExamService
from backend.services.homework_service import HomeworkService
from backend.services.lesson_service import LessonService
from backend.services.message_service import MessageService
from backend.utils.validators import NotFoundError, ValidationError


def build_router(config: Config) -> Router:
    router = Router()

    lessons_repo = LessonsRepository(config.db_path)
    archives_repo = ArchivesRepository(config.db_path)
    homeworks_repo = HomeworksRepository(config.db_path)
    exams_repo = ExamsRepository(config.db_path)
    assistant_repo = AssistantRepository(config.db_path)
    messages_repo = MessagesRepository(config.db_path)

    lesson_service = LessonService(lessons_repo)
    archive_service = ArchiveService(archives_repo, config.archives_dir, config.max_upload_bytes)
    homework_service = HomeworkService(homeworks_repo, config.submissions_dir, config.max_upload_bytes)
    exam_service = ExamService(exams_repo)
    tool_executor = AIToolExecutor(lesson_service, archive_service, homework_service, exam_service)
    assistant_service = AssistantService(assistant_repo, tool_executor)
    homework_service.set_assistant_service(assistant_service)
    message_service = MessageService(messages_repo, assistant_service)

    register_health_routes(router, config.db_path)
    register_lesson_routes(router, lesson_service)
    register_archive_routes(router, archive_service)
    register_homework_routes(router, homework_service)
    register_exam_routes(router, exam_service)
    register_assistant_routes(router, assistant_service)
    register_message_routes(router, message_service)

    return router


class AppHTTPHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *args: Any, config: Config, router: Router, **kwargs: Any) -> None:
        self.config = config
        self.router = router
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise request logs
        pass

    def _send_json(self, status_code: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_file(self, file_path: Path, download_name: str, content_type: str, inline: bool) -> None:
        data = file_path.read_bytes()
        disposition = "inline" if inline else "attachment"
        try:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            ascii_fallback = download_name.encode("ascii", "ignore").decode("ascii") or "file"
            self.send_header(
                "Content-Disposition",
                f'{disposition}; filename="{ascii_fallback}"',
            )
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_frontend(self, raw_path: str) -> None:
        clean = raw_path.split("?", 1)[0]
        if clean == "/" or clean == "":
            target = self.config.frontend_dir / "index.html"
        else:
            rel = clean.lstrip("/")
            candidate = (self.config.frontend_dir / rel).resolve()
            if self.config.frontend_dir.resolve() not in candidate.parents and candidate != self.config.frontend_dir.resolve():
                self._send_json(403, {"error": {"message": "Доступ запрещён"}})
                return
            if candidate.is_file():
                target = candidate
            elif "." not in Path(rel).name:
                # SPA fallback for client routes
                target = self.config.frontend_dir / "index.html"
            else:
                self._send_json(404, {"error": {"message": "Файл не найден"}})
                return

        if not target.exists():
            self._send_json(404, {"error": {"message": "Страница не найдена"}})
            return

        content_type, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            content_type = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            content_type = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            content_type = "text/html; charset=utf-8"

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _dispatch(self, method: str) -> None:
        content_len = int(self.headers.get("Content-Length", "0") or "0")
        if content_len > self.config.max_upload_bytes + 1024 * 1024:
            self._send_json(413, {"error": {"message": "Размер запроса превышает допустимый лимит"}})
            return
        body = self.rfile.read(content_len) if content_len > 0 else b""

        if not self.path.startswith("/api/"):
            if method in ("GET", "HEAD"):
                self._serve_frontend(self.path)
            else:
                self._send_json(405, {"error": {"message": "Метод не поддерживается"}})
            return

        handler, path_params, query = self.router.match(method, self.path)
        if not handler:
            self._send_json(404, {"error": {"message": "Маршрут API не найден"}})
            return

        headers = {k.lower(): v for k, v in self.headers.items()}
        ctx = RequestContext(
            method=method,
            path=self.path,
            query=query,
            headers=headers,
            body=body,
            path_params=path_params,
        )

        try:
            result = handler(ctx)
            if isinstance(result, JsonResponse):
                self._send_json(result.status_code, result.payload)
            elif isinstance(result, FileResponse):
                self._send_file(result.file_path, result.download_name, result.content_type, result.inline)
            else:
                self._send_json(200, result)
        except ValidationError as exc:
            self._send_json(
                exc.status_code,
                {"error": {"message": exc.message, "field": exc.field}},
            )
        except NotFoundError as exc:
            self._send_json(404, {"error": {"message": exc.message}})
        except Exception:
            traceback.print_exc()
            self._send_json(500, {"error": {"message": "Внутренняя ошибка сервера"}})

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")


def create_server(config: Config) -> Tuple[ThreadingHTTPServer, Router]:
    init_db(config)
    router = build_router(config)
    handler_cls = partial(AppHTTPHandler, config=config, router=router)
    server = ThreadingHTTPServer((config.host, config.port), handler_cls)
    return server, router
