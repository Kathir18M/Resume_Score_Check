from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import fitz
import pytest

from app.main import app
from app.schemas.scoring import (
    CategoryEvaluation,
    GeminiEvaluationResult,
    ParsedJobDescription,
    ParsedResume,
)
from app.services.scoring_engine import (
    ScoringEngine,
    ScoringValidationError,
    compute_weighted_score,
    get_scoring_service,
)


def _make_evaluation(
    core: int,
    resp: int,
    exp: int,
    edu: int,
    pref: int,
) -> GeminiEvaluationResult:
    return GeminiEvaluationResult(
        core_skills=CategoryEvaluation(match_percentage=core, evidence="e1"),
        responsibilities_alignment=CategoryEvaluation(match_percentage=resp, evidence="e2"),
        experience_and_projects=CategoryEvaluation(match_percentage=exp, evidence="e3"),
        education_and_certifications=CategoryEvaluation(match_percentage=edu, evidence="e4"),
        preferred_skills_and_tools=CategoryEvaluation(match_percentage=pref, evidence="e5"),
    )


def test_compute_weighted_score_zero() -> None:
    evaluation = _make_evaluation(0, 0, 0, 0, 0)
    score = compute_weighted_score(evaluation)
    assert score == 0
    assert isinstance(score, int)


def test_compute_weighted_score_hundred() -> None:
    evaluation = _make_evaluation(100, 100, 100, 100, 100)
    score = compute_weighted_score(evaluation)
    assert score == 100
    assert isinstance(score, int)


def test_compute_weighted_score_exact_weights() -> None:
    # 100*0.35 + 80*0.25 + 60*0.20 + 50*0.10 + 40*0.10 = 76
    evaluation = _make_evaluation(100, 80, 60, 50, 40)
    assert compute_weighted_score(evaluation) == 76


def test_compute_weighted_score_uses_standard_half_up_rounding() -> None:
    # 90*0.35 + 80*0.25 + 80*0.20 + 80*0.10 + 70*0.10 = 82.5 -> 83 (not banker's 82)
    even_half = _make_evaluation(90, 80, 80, 80, 70)
    assert compute_weighted_score(even_half) == 83

    # 90*0.35 + 80*0.25 + 70*0.20 + 100*0.10 + 60*0.10 = 81.5 -> 82
    odd_half = _make_evaluation(90, 80, 70, 100, 60)
    assert compute_weighted_score(odd_half) == 82

    # 89*0.35 + 80*0.25 + 70*0.20 + 100*0.10 + 63*0.10 = 81.45 -> 81
    below_half = _make_evaluation(89, 80, 70, 100, 63)
    assert compute_weighted_score(below_half) == 81


def test_compute_weighted_score_boundary_conditions() -> None:
    # 1*35 / 100 = 0.35 -> 0
    assert compute_weighted_score(_make_evaluation(1, 0, 0, 0, 0)) == 0
    # 2*35 / 100 = 0.70 -> 1
    assert compute_weighted_score(_make_evaluation(2, 0, 0, 0, 0)) == 1


def test_compute_weighted_score_rejects_empty_or_missing_categories() -> None:
    with pytest.raises(ScoringValidationError, match="empty"):
        compute_weighted_score(None)

    incomplete = SimpleNamespace(
        core_skills=SimpleNamespace(match_percentage=80),
        responsibilities_alignment=SimpleNamespace(match_percentage=80),
        experience_and_projects=SimpleNamespace(match_percentage=80),
        education_and_certifications=SimpleNamespace(match_percentage=80),
        # missing preferred_skills_and_tools
    )
    with pytest.raises(ScoringValidationError, match="Missing required evaluation category"):
        compute_weighted_score(incomplete)


@pytest.mark.parametrize("bad_value", [-1, 101, True, False, 85.5, "85", None])
def test_compute_weighted_score_rejects_invalid_percentages(bad_value: object) -> None:
    malformed = SimpleNamespace(
        core_skills=SimpleNamespace(match_percentage=bad_value),
        responsibilities_alignment=SimpleNamespace(match_percentage=80),
        experience_and_projects=SimpleNamespace(match_percentage=80),
        education_and_certifications=SimpleNamespace(match_percentage=80),
        preferred_skills_and_tools=SimpleNamespace(match_percentage=80),
    )
    with pytest.raises(ScoringValidationError):
        compute_weighted_score(malformed)


def test_scoring_engine_returns_only_integer() -> None:
    mock_gemini = MagicMock()
    mock_gemini.evaluate_match.return_value = _make_evaluation(90, 80, 70, 100, 60)

    engine = ScoringEngine(gemini_service=mock_gemini)
    parsed_resume = ParsedResume(file_type=".pdf", raw_text="Python developer")
    parsed_jd = ParsedJobDescription(raw_text="Looking for Python developer")

    score = engine.score_resume(parsed_resume, parsed_jd)
    assert score == 82
    assert isinstance(score, int)
    assert not isinstance(score, bool)


def test_api_score_endpoint_with_scoring_engine_returns_only_score_json() -> None:
    mock_gemini = MagicMock()
    mock_gemini.evaluate_match.return_value = _make_evaluation(90, 80, 80, 80, 70)

    app.dependency_overrides[get_scoring_service] = lambda: ScoringEngine(
        gemini_service=mock_gemini
    )
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Skills: Python, FastAPI")
    pdf_bytes = doc.tobytes()
    doc.close()

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/score",
                files={"resume": ("resume.pdf", pdf_bytes, "application/pdf")},
                data={"job_description": "Python FastAPI engineer"},
            )
        assert response.status_code == 200
        assert response.json() == {"score": 83}
    finally:
        app.dependency_overrides.clear()
