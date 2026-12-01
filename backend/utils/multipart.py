"""Pure-stdlib multipart/form-data parser without deprecated cgi module."""

from dataclasses import dataclass
from email.parser import BytesParser
from email.policy import default
from typing import Dict, List, Tuple


@dataclass
class UploadedFile:
    field_name: str
    filename: str
    content_type: str
    data: bytes


def parse_multipart_form_data_all(
    content_type: str, body: bytes
) -> Tuple[Dict[str, str], Dict[str, List[UploadedFile]]]:
    """Parse HTTP multipart/form-data payload into text fields and lists of uploaded files."""
    if "multipart/form-data" not in (content_type or "").lower():
        raise ValueError("Expected multipart/form-data Content-Type")

    header_bytes = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
    msg = BytesParser(policy=default).parsebytes(header_bytes + body)
    if not msg.is_multipart():
        raise ValueError("Invalid multipart payload")

    fields: Dict[str, str] = {}
    files: Dict[str, List[UploadedFile]] = {}

    for part in msg.iter_parts():
        disposition = part.get("Content-Disposition", "")
        if not disposition:
            continue
        name = part.get_param("name", header="Content-Disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename is not None:
            if filename == "" and len(payload) == 0:
                continue
            files.setdefault(name, []).append(
                UploadedFile(
                    field_name=name,
                    filename=filename,
                    content_type=part.get_content_type() or "application/octet-stream",
                    data=payload,
                )
            )
        else:
            charset = part.get_content_charset("utf-8")
            fields[name] = payload.decode(charset, errors="replace")

    return fields, files


def parse_multipart_form_data(content_type: str, body: bytes) -> Tuple[Dict[str, str], Dict[str, UploadedFile]]:
    """Parse HTTP multipart/form-data payload into text fields and single uploaded files."""
    fields, files_multi = parse_multipart_form_data_all(content_type, body)
    single_files = {k: v[0] for k, v in files_multi.items() if v}
    return fields, single_files
