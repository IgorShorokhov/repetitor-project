"""Comprehensive unit tests for validators, multipart parser, PDF generator, and domain helpers."""

from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest

from backend.services.homework_service import is_homework_actual
from backend.utils.multipart import parse_multipart_form_data, parse_multipart_form_data_all
from backend.utils.pdf_gen import generate_lecture_pdf
from backend.utils.pdf_reader import extract_pdf_text
from backend.utils.validators import (
    ValidationError,
    parse_positive_int,
    require_non_empty,
    sanitize_filename,
    validate_choice,
    validate_iso_datetime,
    validate_url,
    verify_pdf_bytes,
)


class ValidatorsTestCase(unittest.TestCase):
    def test_require_non_empty(self) -> None:
        self.assertEqual(require_non_empty("  Алгебра  ", "Предмет"), "Алгебра")
        with self.assertRaises(ValidationError):
            require_non_empty("   ", "Предмет")
        with self.assertRaises(ValidationError):
            require_non_empty(123, "Предмет")
        with self.assertRaises(ValidationError):
            require_non_empty("a" * 20, "Предмет", max_len=10)

    def test_validate_url(self) -> None:
        self.assertEqual(validate_url("https://telemost.yandex.ru/j/12345"), "https://telemost.yandex.ru/j/12345")
        self.assertEqual(validate_url("http://localhost:8080/room"), "http://localhost:8080/room")
        for bad in ["not-a-url", "ftp://example.com/file", "javascript:alert(1)", "https://"]:
            with self.assertRaises(ValidationError):
                validate_url(bad)

    def test_parse_positive_int(self) -> None:
        self.assertEqual(parse_positive_int("42", "Баллы", minimum=1, maximum=100), 42)
        self.assertEqual(parse_positive_int("", "Баллы", default=10), 10)
        with self.assertRaises(ValidationError):
            parse_positive_int("abc", "Баллы")
        with self.assertRaises(ValidationError):
            parse_positive_int(0, "Баллы", minimum=1, maximum=10)
        with self.assertRaises(ValidationError):
            parse_positive_int(101, "Баллы", minimum=1, maximum=100)

    def test_validate_choice_and_datetime(self) -> None:
        self.assertEqual(validate_choice("ЕГЭ", ("ОГЭ", "ЕГЭ"), "Формат"), "ЕГЭ")
        with self.assertRaises(ValidationError):
            validate_choice("ВПР", ("ОГЭ", "ЕГЭ"), "Формат")

        self.assertEqual(validate_iso_datetime("2026-12-01T18:30"), "2026-12-01T18:30")
        self.assertTrue(validate_iso_datetime("2026-12-01T18:30:00Z").endswith("Z"))
        with self.assertRaises(ValidationError):
            validate_iso_datetime("01.12.2026 18:30")

    def test_sanitize_filename_strips_traversal(self) -> None:
        self.assertEqual(sanitize_filename("../../secret/notes.pdf"), "notes.pdf")
        self.assertEqual(sanitize_filename("C:\\fakepath\\фото решения.png"), "фото решения.png")
        self.assertEqual(sanitize_filename("..."), "document")

    def test_verify_pdf_bytes_checks_magic_header_and_extension(self) -> None:
        verify_pdf_bytes(b"%PDF-1.4\n...", "lecture.pdf")
        verify_pdf_bytes(b"  %PDF-1.7\n...", "LECTURE.PDF")
        for bad_bytes, bad_name in [
            (b"", "empty.pdf"),
            (b"NOT_A_PDF", "lecture.pdf"),
            (b"%PDF-1.4\n...", "lecture.txt"),
            (b"%PDF-1.4\n...", "lecture.png"),
        ]:
            with self.assertRaises(ValidationError):
                verify_pdf_bytes(bad_bytes, bad_name)

    def test_homework_actual_vs_past(self) -> None:
        now = datetime(2026, 12, 1, 12, 0)
        future_hw = {"due_at": (now + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"), "is_archived": 0}
        exact_hw = {"due_at": now.strftime("%Y-%m-%dT%H:%M"), "is_archived": 0}
        overdue_hw = {"due_at": (now - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M"), "is_archived": 0}
        archived_hw = {"due_at": (now + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M"), "is_archived": 1}

        self.assertTrue(is_homework_actual(future_hw, now=now))
        self.assertTrue(is_homework_actual(exact_hw, now=now))
        self.assertFalse(is_homework_actual(overdue_hw, now=now))
        self.assertFalse(is_homework_actual(archived_hw, now=now))

    def test_multipart_parser_single_and_multiple_files(self) -> None:
        boundary = "----TestBoundary7MA4YWxkTrZu0gW"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="student_name"\r\n\r\n'
            "Иван Петров\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="files"; filename="p1.png"\r\n'
            "Content-Type: image/png\r\n\r\n"
            "PNGDATA1\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="files"; filename="p2.pdf"\r\n'
            "Content-Type: application/pdf\r\n\r\n"
            "%PDF-1.4\nhello\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        fields, files_multi = parse_multipart_form_data_all(f"multipart/form-data; boundary={boundary}", body)
        self.assertEqual(fields["student_name"], "Иван Петров")
        self.assertEqual(len(files_multi["files"]), 2)
        self.assertEqual(files_multi["files"][0].filename, "p1.png")
        self.assertEqual(files_multi["files"][1].filename, "p2.pdf")

        _, single = parse_multipart_form_data(f"multipart/form-data; boundary={boundary}", body)
        self.assertEqual(single["files"].filename, "p1.png")

    def test_pdf_generator_creates_multipage_valid_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "sample.pdf"
            size = generate_lecture_pdf(
                pdf_path,
                "Test Lecture",
                "Mathematics",
                [
                    ["## Page 1", "Equation x^2 + y^2 = R^2"],
                    ["## Page 2", "---", "Second page content"],
                ],
            )
            self.assertGreater(size, 300)
            raw = pdf_path.read_bytes()
            self.assertTrue(raw.startswith(b"%PDF-1.4"))
            self.assertIn(b"/Count 2", raw)
            self.assertIn(b"%%EOF", raw)
            extracted = extract_pdf_text(pdf_path)
            self.assertIn("Equation x^2 + y^2 = R^2", extracted)
            self.assertIn("Second page content", extracted)


if __name__ == "__main__":
    unittest.main()
