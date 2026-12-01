"""Lightweight declarative HTTP router with path parameters and unified responses."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional, Pattern, Tuple
from urllib.parse import parse_qs, unquote

from backend.utils.multipart import (
    UploadedFile,
    parse_multipart_form_data,
    parse_multipart_form_data_all,
)
from backend.utils.validators import ValidationError


@dataclass
class JsonResponse:
    status_code: int
    payload: Any


@dataclass
class FileResponse:
    file_path: Path
    download_name: str
    content_type: str
    inline: bool = True


@dataclass
class RequestContext:
    method: str
    path: str
    query: Dict[str, str]
    headers: Dict[str, str]
    body: bytes
    path_params: Dict[str, str]

    def read_json(self) -> Dict[str, Any]:
        if not self.body:
            return {}
        try:
            parsed = json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError("Некорректный формат JSON в теле запроса") from exc
        if not isinstance(parsed, dict):
            raise ValidationError("Тело JSON должно быть объектом")
        return parsed

    def read_multipart(self) -> Tuple[Dict[str, str], Dict[str, UploadedFile]]:
        content_type = self.headers.get("content-type", "")
        try:
            return parse_multipart_form_data(content_type, self.body)
        except ValueError as exc:
            raise ValidationError("Ожидается запрос multipart/form-data") from exc

    def read_multipart_all(self) -> Tuple[Dict[str, str], Dict[str, List[UploadedFile]]]:
        content_type = self.headers.get("content-type", "")
        try:
            return parse_multipart_form_data_all(content_type, self.body)
        except ValueError as exc:
            raise ValidationError("Ожидается запрос multipart/form-data") from exc


HandlerFn = Callable[[RequestContext], Any]


class Router:
    def __init__(self) -> None:
        self._routes: List[Tuple[str, Pattern[str], HandlerFn]] = []

    def add(self, method: str, pattern: str, handler: HandlerFn) -> None:
        regex_str = "^" + re.sub(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", r"(?P<\1>[^/]+)", pattern) + "$"
        self._routes.append((method.upper(), re.compile(regex_str), handler))

    def get(self, pattern: str, handler: HandlerFn) -> None:
        self.add("GET", pattern, handler)

    def post(self, pattern: str, handler: HandlerFn) -> None:
        self.add("POST", pattern, handler)

    def patch(self, pattern: str, handler: HandlerFn) -> None:
        self.add("PATCH", pattern, handler)

    def delete(self, pattern: str, handler: HandlerFn) -> None:
        self.add("DELETE", pattern, handler)

    def match(self, method: str, raw_path: str) -> Tuple[Optional[HandlerFn], Dict[str, str], Dict[str, str]]:
        if "?" in raw_path:
            path_part, query_part = raw_path.split("?", 1)
        else:
            path_part, query_part = raw_path, ""
        clean_path = unquote(path_part)
        parsed_qs = parse_qs(query_part, keep_blank_values=False)
        query = {k: v[0] for k, v in parsed_qs.items() if v}

        for route_method, regex, handler in self._routes:
            if route_method != method.upper():
                continue
            m = regex.match(clean_path)
            if m:
                return handler, m.groupdict(), query
        return None, {}, query
