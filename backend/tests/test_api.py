import io
from types import SimpleNamespace
from unittest.mock import MagicMock

import docx
import fitz
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import pytest

from app.core.config import settings
from app.main import app
from app.schemas.scoring import CategoryEvaluation, GeminiEvaluationResult
from app.services.gemini_service import GeminiService
from app.services.scoring_engine import ScoringEngine, get_scoring_service

PDF_MIME = "application/pdf"
DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def _valid_pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Skills: Python, FastAPI\nExperience: 4 years")
    data = doc.tobytes()
    doc.close()
    return data


def _valid_docx_bytes() -> bytes:
    document = docx.Document()
    document.add_paragraph("Skills: React, TypeScript, Tailwind CSS")
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def _valid_gemini_json() -> str:
    return GeminiEvaluationResult(
        core_skills=CategoryEvaluation(match_percentage=90, evidence="Python"),
        responsibilities_alignment=CategoryEvaluation(match_percentage=80, evidence="APIs"),
        experience_and_projects=CategoryEvaluation(match_percentage=80, evidence="4 yrs"),
        education_and_certifications=CategoryEvaluation(match_percentage=80, evidence="BS"),
        preferred_skills_and_tools=CategoryEvaluation(match_percentage=70, evidence="Git"),
    ).model_dump_json()


@pytest.fixture()
def mock_gemini_client():
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(
        text=_valid_gemini_json(),
        parsed=None,
    )
    gemini_service = GeminiService(
        api_key="test-api-key",
        model="gemini-2.5-flash",
        max_retries=1,
        client=client,
        sleep_fn=lambda _: None,
    )
    app.dependency_overrides[get_scoring_service] = lambda: ScoringEngine(
        gemini_service=gemini_service
    )
    yield client
    app.dependency_overrides.clear()


def test_health_check() -> None:
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_score_valid_pdf_full_pipeline(mock_gemini_client: MagicMock) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/score",
            files={"resume": ("resume.pdf", _valid_pdf_bytes(), PDF_MIME)},
            data={"job_description": "Seeking a Python FastAPI engineer."},
        )
    assert response.status_code == 200
    body = response.json()
    assert body == {"score": 83}
    assert list(body.keys()) == ["score"]


def test_score_valid_docx_full_pipeline(mock_gemini_client: MagicMock) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/score",
            files={"resume": ("resume.docx", _valid_docx_bytes(), DOCX_MIME)},
            data={"job_description": "Seeking a React TypeScript developer."},
        )
    assert response.status_code == 200
    assert response.json() == {"score": 83}


def test_score_handles_invalid_api_key_safely(mock_gemini_client: MagicMock) -> None:
    mock_gemini_client.models.generate_content.side_effect = genai_errors.APIError(
        403, {"error": {"message": "API key not valid"}}
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/score",
            files={"resume": ("resume.pdf", _valid_pdf_bytes(), PDF_MIME)},
            data={"job_description": "Python backend developer"},
        )
    assert response.status_code == 503
    assert "test-api-key" not in response.text
    assert "authentication" in response.json()["detail"].lower()


def test_score_handles_model_timeout_failure(mock_gemini_client: MagicMock) -> None:
    mock_gemini_client.models.generate_content.side_effect = TimeoutError("timed out")
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/score",
            files={"resume": ("resume.pdf", _valid_pdf_bytes(), PDF_MIME)},
            data={"job_description": "Python backend developer"},
        )
    assert response.status_code == 504
    assert "timed out" in response.json()["detail"].lower()


def test_score_rejects_corrupted_pdf(mock_gemini_client: MagicMock) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/score",
            files={"resume": ("resume.pdf", b"%PDF-corrupt", PDF_MIME)},
            data={"job_description": "Python backend developer"},
        )
    assert response.status_code == 400
    assert "corrupted" in response.json()["detail"].lower()


def test_score_rejects_invalid_file_extension(mock_gemini_client: MagicMock) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/score",
            files={"resume": ("resume.txt", b"plain text resume", "text/plain")},
            data={"job_description": "Python backend developer"},
        )
    assert response.status_code == 400
    assert "PDF and DOCX" in response.json()["detail"]


def test_score_rejects_oversized_file(mock_gemini_client: MagicMock) -> None:
    oversized_bytes = b"a" * (settings.max_resume_size_bytes + 1)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/score",
            files={"resume": ("large.pdf", oversized_bytes, PDF_MIME)},
            data={"job_description": "Python backend developer"},
        )
    assert response.status_code == 413
    assert "5 MB" in response.json()["detail"]


def test_score_rejects_missing_and_empty_job_description(
    mock_gemini_client: MagicMock,
) -> None:
    with TestClient(app) as client:
        missing_res = client.post(
            "/api/v1/score",
            files={"resume": ("resume.pdf", _valid_pdf_bytes(), PDF_MIME)},
        )
        empty_res = client.post(
            "/api/v1/score",
            files={"resume": ("resume.pdf", _valid_pdf_bytes(), PDF_MIME)},
            data={"job_description": "   \n\t  "},
        )
    assert missing_res.status_code == 422
    assert empty_res.status_code == 400
