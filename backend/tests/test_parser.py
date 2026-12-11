import io

import docx
import fitz
import pytest

from app.core.config import settings
from app.services.jd_parser import parse_job_description, validate_and_normalize_jd
from app.services.resume_parser import parse_resume_document, validate_resume_upload

PDF_MIME = "application/pdf"
DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def _make_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def _make_docx_bytes(paragraphs: list[str]) -> bytes:
    document = docx.Document()
    for p in paragraphs:
        document.add_paragraph(p)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def test_parse_pdf_resume_extracts_sections() -> None:
    pdf_bytes = _make_pdf_bytes(
        "Skills\nPython, FastAPI, Docker\n"
        "Experience\nBackend Engineer at Acme (2021-2024)\n"
        "Education\nB.S. in Computer Science\n"
        "Certifications\nAWS Certified Developer\n"
        "Projects\nResumeMatch AI"
    )
    parsed = parse_resume_document(pdf_bytes, "resume.pdf", PDF_MIME)
    assert parsed.file_type == ".pdf"
    assert "Python, FastAPI, Docker" in parsed.sections.skills
    assert "Backend Engineer at Acme (2021-2024)" in parsed.sections.experience
    assert "B.S. in Computer Science" in parsed.sections.education
    assert "AWS Certified Developer" in parsed.sections.certifications
    assert "ResumeMatch AI" in parsed.sections.projects


def test_parse_docx_resume_extracts_sections() -> None:
    docx_bytes = _make_docx_bytes(
        [
            "Skills: TypeScript, React, Tailwind CSS",
            "Internships",
            "Software Engineering Intern at Beta Corp",
        ]
    )
    parsed = parse_resume_document(docx_bytes, "resume.docx", DOCX_MIME)
    assert parsed.file_type == ".docx"
    assert "TypeScript, React, Tailwind CSS" in parsed.sections.skills
    assert "Software Engineering Intern at Beta Corp" in parsed.sections.internships


def test_parse_pdf_rejects_corrupted_file() -> None:
    with pytest.raises(ValueError, match="corrupted or unreadable"):
        parse_resume_document(b"%PDF-broken-bytes", "bad.pdf", PDF_MIME)


def test_parse_docx_rejects_corrupted_file() -> None:
    with pytest.raises(ValueError, match="corrupted or unreadable"):
        parse_resume_document(b"not-a-zip-docx", "bad.docx", DOCX_MIME)


def test_parse_pdf_rejects_empty_text() -> None:
    empty_pdf = _make_pdf_bytes("")
    with pytest.raises(ValueError, match="no readable text"):
        parse_resume_document(empty_pdf, "empty.pdf", PDF_MIME)


def test_parse_docx_rejects_empty_text() -> None:
    empty_docx = _make_docx_bytes(["   "])
    with pytest.raises(ValueError, match="no readable text"):
        parse_resume_document(empty_docx, "empty.docx", DOCX_MIME)


def test_parse_pdf_rejects_encrypted_document() -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Confidential Resume")
    encrypted_bytes = doc.tobytes(
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner123",
        user_pw="user123",
    )
    doc.close()

    with pytest.raises(ValueError, match="Encrypted"):
        parse_resume_document(encrypted_bytes, "locked.pdf", PDF_MIME)


def test_parse_pdf_rejects_scanned_image_only_pdf() -> None:
    doc = fitz.open()
    page = doc.new_page()
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 10, 10), 0)
    pix.clear_with(255)
    page.insert_image(fitz.Rect(10, 10, 50, 50), pixmap=pix)
    scanned_bytes = doc.tobytes()
    doc.close()

    with pytest.raises(ValueError, match="Scanned or image-only"):
        parse_resume_document(scanned_bytes, "scanned.pdf", PDF_MIME)


def test_validate_resume_upload_rejects_oversized() -> None:
    with pytest.raises(OverflowError, match="5 MB"):
        validate_resume_upload(
            "cv.pdf",
            PDF_MIME,
            b"x" * (settings.max_resume_size_bytes + 1),
        )


def test_parse_job_description_extracts_structured_fields() -> None:
    jd_text = """
    Role: Senior Backend Engineer
    Required Skills:
    - Python and FastAPI with 5+ years of experience
    - PostgreSQL and Docker
    Preferred Skills:
    - Kubernetes and GCP
    Responsibilities:
    - Design scalable REST APIs
    Education:
    - Bachelor's degree in Computer Science
    """
    parsed = parse_job_description(jd_text)
    assert parsed.role_title == "Senior Backend Engineer"
    assert any("Python" in s for s in parsed.mandatory_skills)
    assert any("Kubernetes" in s for s in parsed.preferred_skills)
    assert any("5+ years" in e for e in parsed.experience_requirements)
    assert any("REST APIs" in r for r in parsed.responsibilities)
    assert any("Bachelor" in ed for ed in parsed.education_and_certifications)
    assert "Python" in parsed.tools_and_technologies
    assert "FastAPI" in parsed.tools_and_technologies


def test_validate_and_normalize_jd_rejects_empty_and_oversized() -> None:
    with pytest.raises(ValueError, match="empty"):
        validate_and_normalize_jd("   ")

    with pytest.raises(ValueError, match="maximum length"):
        validate_and_normalize_jd("a" * (settings.max_jd_length + 1))
