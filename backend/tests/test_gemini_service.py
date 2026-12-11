from types import SimpleNamespace
from unittest.mock import MagicMock

from google.genai import errors as genai_errors
import pytest

from app.schemas.scoring import (
    CategoryEvaluation,
    GeminiEvaluationResult,
    ParsedJobDescription,
    ParsedResume,
)
from app.services.gemini_service import GeminiService, GeminiServiceError


def _sample_inputs() -> tuple[ParsedResume, ParsedJobDescription]:
    resume = ParsedResume(
        file_type=".pdf",
        raw_text="Python, FastAPI, PostgreSQL. 4 years backend experience.",
    )
    jd = ParsedJobDescription(
        raw_text="Senior Python Engineer with FastAPI and PostgreSQL.",
        role_title="Senior Python Engineer",
        mandatory_skills=["Python", "FastAPI"],
    )
    return resume, jd


def _valid_evaluation_json() -> str:
    result = GeminiEvaluationResult(
        core_skills=CategoryEvaluation(
            match_percentage=90,
            evidence="Resume lists Python and FastAPI.",
            missing_evidence=[],
        ),
        responsibilities_alignment=CategoryEvaluation(
            match_percentage=80,
            evidence="4 years of backend API development.",
            missing_evidence=[],
        ),
        experience_and_projects=CategoryEvaluation(
            match_percentage=85,
            evidence="Backend experience matches role level.",
            missing_evidence=[],
        ),
        education_and_certifications=CategoryEvaluation(
            match_percentage=50,
            evidence="No degree listed.",
            missing_evidence=["B.S. in Computer Science"],
        ),
        preferred_skills_and_tools=CategoryEvaluation(
            match_percentage=70,
            evidence="PostgreSQL listed.",
            missing_evidence=["Docker"],
        ),
    )
    return result.model_dump_json()


def test_evaluate_match_returns_validated_categories() -> None:
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=_valid_evaluation_json(),
        parsed=None,
    )
    service = GeminiService(
        api_key="test-key",
        model="gemini-2.5-flash",
        client=mock_client,
        sleep_fn=lambda _: None,
    )
    resume, jd = _sample_inputs()
    result = service.evaluate_match(resume, jd)

    assert result.core_skills.match_percentage == 90
    assert result.responsibilities_alignment.match_percentage == 80
    assert result.experience_and_projects.match_percentage == 85
    assert result.education_and_certifications.match_percentage == 50
    assert result.preferred_skills_and_tools.match_percentage == 70
    assert mock_client.models.generate_content.call_count == 1


def test_evaluate_match_retries_on_malformed_json_then_succeeds() -> None:
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        SimpleNamespace(text="{not valid json", parsed=None),
        SimpleNamespace(text=_valid_evaluation_json(), parsed=None),
    ]
    service = GeminiService(
        api_key="test-key",
        model="gemini-2.5-flash",
        max_retries=2,
        client=mock_client,
        sleep_fn=lambda _: None,
    )
    resume, jd = _sample_inputs()
    result = service.evaluate_match(resume, jd)

    assert result.core_skills.match_percentage == 90
    assert mock_client.models.generate_content.call_count == 2


def test_evaluate_match_rejects_out_of_range_percentage() -> None:
    bad_json = _valid_evaluation_json().replace('"match_percentage":90', '"match_percentage":150')
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=bad_json,
        parsed=None,
    )
    service = GeminiService(
        api_key="test-key",
        model="gemini-2.5-flash",
        max_retries=1,
        client=mock_client,
        sleep_fn=lambda _: None,
    )
    resume, jd = _sample_inputs()

    with pytest.raises(GeminiServiceError) as exc_info:
        service.evaluate_match(resume, jd)
    assert exc_info.value.status_code == 502
    assert mock_client.models.generate_content.call_count == 2


def test_evaluate_match_retries_on_timeout_and_raises_504() -> None:
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = TimeoutError("timed out")
    service = GeminiService(
        api_key="test-key",
        model="gemini-2.5-flash",
        max_retries=2,
        client=mock_client,
        sleep_fn=lambda _: None,
    )
    resume, jd = _sample_inputs()

    with pytest.raises(GeminiServiceError) as exc_info:
        service.evaluate_match(resume, jd)
    assert exc_info.value.status_code == 504
    assert mock_client.models.generate_content.call_count == 3


def test_evaluate_match_handles_rate_limit_429() -> None:
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = genai_errors.APIError(
        429, {"error": {"message": "Quota exceeded"}}
    )
    service = GeminiService(
        api_key="test-key",
        model="gemini-2.5-flash",
        max_retries=1,
        client=mock_client,
        sleep_fn=lambda _: None,
    )
    resume, jd = _sample_inputs()

    with pytest.raises(GeminiServiceError) as exc_info:
        service.evaluate_match(resume, jd)
    assert exc_info.value.status_code == 429
    assert mock_client.models.generate_content.call_count == 2


def test_evaluate_match_requires_api_key() -> None:
    service = GeminiService(api_key="", model="gemini-2.5-flash")
    resume, jd = _sample_inputs()

    with pytest.raises(GeminiServiceError) as exc_info:
        service.evaluate_match(resume, jd)
    assert exc_info.value.status_code == 503
