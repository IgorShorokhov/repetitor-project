"""Minimal pure-Python valid PDF generator for realistic seed lecture notes."""

from pathlib import Path
from typing import List


def _pdf_escape(text: str) -> str:
    # Keep PDF strings safe for standard Type1 Helvetica encoding (Latin/ASCII/math symbols)
    safe = text.encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def generate_lecture_pdf(
    output_path: Path,
    header_title: str,
    subtitle: str,
    sections: List[List[str]],
) -> int:
    """Write a multi-page valid PDF 1.4 file with clean layout and return its byte size."""
    pages_streams: List[bytes] = []
    total_pages = max(1, len(sections))

    for page_idx, lines in enumerate(sections, start=1):
        cmds: List[str] = []
        # Top subtle header rule and band
        cmds.append("0.96 0.95 0.93 rg 42 745 511 54 re f")
        cmds.append("0.14 0.32 0.78 rg 42 745 511 2.5 re f")
        # Header text
        cmds.append("BT /F2 15 Tf 0.09 0.10 0.14 rg 56 776 Td (" + _pdf_escape(header_title) + ") Tj ET")
        cmds.append("BT /F1 10 Tf 0.34 0.37 0.43 rg 56 758 Td (" + _pdf_escape(subtitle) + ") Tj ET")

        # Body content lines
        y = 710
        for line in lines:
            if y < 72:
                break
            if line.startswith("## "):
                y -= 8
                cmds.append("BT /F2 12 Tf 0.14 0.32 0.78 rg 52 " + str(y) + " Td (" + _pdf_escape(line[3:]) + ") Tj ET")
                y -= 18
            elif line.startswith("---"):
                cmds.append(f"0.85 0.84 0.80 RG 1 w 52 {y + 4} m 545 {y + 4} l S")
                y -= 14
            else:
                cmds.append("BT /F1 10.5 Tf 0.12 0.13 0.17 rg 52 " + str(y) + " Td (" + _pdf_escape(line) + ") Tj ET")
                y -= 16

        # Footer
        cmds.append("0.85 0.84 0.80 RG 0.8 w 42 52 m 553 52 l S")
        footer = f"Repetitor Studio  |  Lecture Archive  |  Page {page_idx} / {total_pages}"
        cmds.append("BT /F1 9 Tf 0.42 0.45 0.50 rg 52 36 Td (" + _pdf_escape(footer) + ") Tj ET")

        stream_bytes = "\n".join(cmds).encode("latin-1", errors="replace")
        pages_streams.append(stream_bytes)

    # Assemble PDF objects
    objects: List[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font F1 (Helvetica), 4: Font F2 (Helvetica-Bold)
    # Subsequent pairs: Page obj (5 + 2*i), Content stream (6 + 2*i)
    page_ids = [5 + 2 * i for i in range(len(pages_streams))]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

    for i, stream_bytes in enumerate(pages_streams):
        page_obj_id = 5 + 2 * i
        content_obj_id = 6 + 2 * i
        page_obj = (
            f"{page_obj_id} 0 obj\n"
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_obj_id} 0 R >>\n"
            f"endobj\n"
        ).encode("ascii")
        content_obj = (
            f"{content_obj_id} 0 obj\n"
            f"<< /Length {len(stream_bytes)} >>\n"
            f"stream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )
        objects.append(page_obj)
        objects.append(content_obj)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_chunks = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets = [0]
    current_offset = len(pdf_chunks[0])

    for obj in objects:
        offsets.append(current_offset)
        pdf_chunks.append(obj)
        current_offset += len(obj)

    xref_offset = current_offset
    xref_lines = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")]
    for off in offsets[1:]:
        xref_lines.append(f"{off:010d} 00000 n \n".encode("ascii"))

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("ascii")

    full_bytes = b"".join(pdf_chunks + xref_lines + [trailer])
    output_path.write_bytes(full_bytes)
    return len(full_bytes)
