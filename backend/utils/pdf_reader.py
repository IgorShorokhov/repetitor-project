"""Pure-Python PDF text extractor for AI assistant read-only archive inspection."""

from pathlib import Path
import re
from typing import List
import zlib


_STREAM_RE = re.compile(rb"(\<\<.*?\>\>)\s*stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
_PARENS_RE = re.compile(rb"\((?:\\.|[^\\()])*\)")
_TJ_LINE_RE = re.compile(rb"(?:\((?:\\.|[^\\()])*\)|\[(?:.*?)\])\s*T[jJ]", re.DOTALL)


def _unescape_pdf_literal(raw: bytes) -> str:
    # Strip outer parentheses
    inner = raw[1:-1]
    out = bytearray()
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == 92 and i + 1 < len(inner):  # backslash
            nxt = inner[i + 1]
            if nxt in (40, 41, 92):  # (, ), \
                out.append(nxt)
                i += 2
                continue
            if nxt == ord("n"):
                out.append(10)
                i += 2
                continue
            if nxt == ord("r"):
                out.append(13)
                i += 2
                continue
            if nxt == ord("t"):
                out.append(9)
                i += 2
                continue
        out.append(ch)
        i += 1
    if out.startswith(b"\xfe\xff"):
        return out[2:].decode("utf-16-be", errors="replace")
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return out.decode("latin-1", errors="replace")


def extract_pdf_text(pdf_path: Path, max_chars: int = 12000) -> str:
    """Extract readable text blocks from a PDF file without external dependencies."""
    if not pdf_path.exists():
        return ""
    data = pdf_path.read_bytes()
    lines: List[str] = []

    for dict_bytes, stream_bytes in _STREAM_RE.findall(data):
        decoded = stream_bytes
        if b"/FlateDecode" in dict_bytes:
            try:
                decoded = zlib.decompress(stream_bytes)
            except zlib.error:
                continue

        for match in _TJ_LINE_RE.finditer(decoded):
            chunk = match.group(0)
            parts = [_unescape_pdf_literal(p) for p in _PARENS_RE.findall(chunk)]
            line = "".join(parts).strip()
            if line:
                lines.append(line)

    text = "\n".join(lines).strip()
    if len(text) > max_chars:
        return text[:max_chars] + "\n... [текст PDF сокращён по лимиту]"
    return text or "[Текст из PDF не удалось извлечь — возможно, файл состоит из сканов/изображений]"
