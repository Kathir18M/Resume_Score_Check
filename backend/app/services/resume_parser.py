"""Resume validation, text extraction (PyMuPDF / python-docx), and section parsing."""

import io
import re
import zipfile
from pathlib import Path

import docx
import fitz
from docx.opc.exceptions import PackageNotFoundError

from app.core.config import settings
from app.schemas.scoring import ParsedResume, ResumeSections

ALLOWED_MIME_BY_EXTENSION: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

_SECTION_ALIASES: dict[str, str] = {
    "skills": "skills",
    "technical skills": "skills",
    "core skills": "skills",
    "competencies": "skills",
    "education": "education",
    "academic background": "education",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment history": "experience",
    "internships": "internships",
    "internship": "internships",
    "internship experience": "internships",
    "certifications": "certifications",
    "certificates": "certifications",
    "licenses & certifications": "certifications",
    "projects": "projects",
    "personal projects": "projects",
    "key projects": "projects",
}

_BULLET_PATTERN = re.compile(r"^[\s\u2022\u25aa\u25cf\u25cb\-\*\u2013\u2014]+")
_ZERO_WIDTH_PATTERN = re.compile(r"[\u200b\u200c\u200d\ufeff\xa0]")
_MULTI_SPACE_PATTERN = re.compile(r"[ \t]+")
_MULTI_NEWLINE_PATTERN = re.compile(r"\n{3,}")


def validate_resume_upload(
    filename: str | None,
    content_type: str | None,
    file_bytes: bytes,
) -> str:
    """Validate uploaded resume extension, MIME type, and size in memory."""
    if not filename:
        raise ValueError("Resume filename is required.")

    extension = Path(filename).suffix.lower()
    expected_mime = ALLOWED_MIME_BY_EXTENSION.get(extension)
    if expected_mime is None:
        raise ValueError("Unsupported file format. Only PDF and DOCX files are accepted.")

    if content_type != expected_mime:
        raise ValueError(
            "Invalid file MIME type. Only valid PDF and DOCX documents are accepted."
        )

    if len(file_bytes) == 0:
        raise ValueError("Uploaded resume file is empty.")

    if len(file_bytes) > settings.max_resume_size_bytes:
        raise OverflowError("Resume file exceeds the maximum allowed size of 5 MB.")

    return extension


def normalize_resume_text(raw_text: str) -> str:
    """Normalize whitespace and strip irrelevant formatting artifacts."""
    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _ZERO_WIDTH_PATTERN.sub(" ", cleaned)

    lines: list[str] = []
    for line in cleaned.split("\n"):
        normalized_line = _MULTI_SPACE_PATTERN.sub(" ", line).strip()
        normalized_line = _BULLET_PATTERN.sub("", normalized_line).strip()
        lines.append(normalized_line)

    joined = "\n".join(lines)
    return _MULTI_NEWLINE_PATTERN.sub("\n\n", joined).strip()


def _extract_pdf_text(file_bytes: bytes) -> str:
    """Extract text from a PDF in memory using PyMuPDF, detecting encrypted/scanned/corrupt files."""
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except (fitz.FileDataError, RuntimeError, ValueError) as exc:
        raise ValueError("The uploaded PDF file is corrupted or unreadable.") from exc

    try:
        if doc.is_encrypted or doc.needs_pass:
            raise ValueError("Encrypted or password-protected PDFs are not supported.")

        if doc.page_count == 0:
            raise ValueError("The uploaded PDF contains no pages.")

        page_texts: list[str] = []
        has_images = False
        for page in doc:
            text = page.get_text("text") or ""
            page_texts.append(text)
            if not has_images and page.get_images(full=False):
                has_images = True

        combined_text = "\n".join(page_texts)
        normalized = normalize_resume_text(combined_text)

        if not any(ch.isalnum() for ch in normalized):
            if has_images:
                raise ValueError(
                    "Scanned or image-only PDFs are not supported. "
                    "Please upload a text-based PDF or DOCX file."
                )
            raise ValueError("The uploaded PDF contains no readable text.")

        return normalized
    finally:
        doc.close()


def _extract_docx_text(file_bytes: bytes) -> str:
    """Extract text from a DOCX in memory using python-docx."""
    try:
        document = docx.Document(io.BytesIO(file_bytes))
    except (PackageNotFoundError, zipfile.BadZipFile, ValueError, KeyError) as exc:
        raise ValueError("The uploaded DOCX file is corrupted or unreadable.") from exc

    parts: list[str] = [p.text for p in document.paragraphs if p.text and p.text.strip()]

    for table in document.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))

    normalized = normalize_resume_text("\n".join(parts))
    if not any(ch.isalnum() for ch in normalized):
        raise ValueError("The uploaded DOCX document contains no readable text.")

    return normalized


def _extract_sections(normalized_text: str) -> ResumeSections:
    """Extract explicitly labeled resume sections without inferring missing qualifications."""
    buckets: dict[str, list[str]] = {
        "skills": [],
        "education": [],
        "experience": [],
        "internships": [],
        "certifications": [],
        "projects": [],
    }
    current_section: str | None = None

    for raw_line in normalized_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        heading_key = line.rstrip(":").strip().lower()
        if heading_key in _SECTION_ALIASES:
            current_section = _SECTION_ALIASES[heading_key]
            continue

        # Support inline headings like "Skills: Python, FastAPI"
        if ":" in line:
            prefix, remainder = line.split(":", 1)
            prefix_key = prefix.strip().lower()
            if prefix_key in _SECTION_ALIASES:
                current_section = _SECTION_ALIASES[prefix_key]
                if remainder.strip():
                    buckets[current_section].append(remainder.strip())
                continue

        if current_section is not None:
            buckets[current_section].append(line)

    return ResumeSections(**buckets)


def parse_resume_document(
    file_bytes: bytes,
    filename: str | None,
    content_type: str | None,
) -> ParsedResume:
    """Validate and parse an uploaded PDF or DOCX resume in memory."""
    extension = validate_resume_upload(
        filename=filename,
        content_type=content_type,
        file_bytes=file_bytes,
    )

    if extension == ".pdf":
        text = _extract_pdf_text(file_bytes)
    else:
        text = _extract_docx_text(file_bytes)

    sections = _extract_sections(text)
    return ParsedResume(file_type=extension, raw_text=text, sections=sections)
