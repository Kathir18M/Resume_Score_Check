"""Deterministic weighted scoring engine for 5-category resume evaluation."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Protocol

from app.schemas.scoring import (
    GeminiEvaluationResult,
    ParsedJobDescription,
    ParsedResume,
)
from app.services.gemini_service import GeminiService

CATEGORY_WEIGHTS: dict[str, int] = {
    "core_skills": 35,
    "responsibilities_alignment": 25,
    "experience_and_projects": 20,
    "education_and_certifications": 10,
    "preferred_skills_and_tools": 10,
}


class ScoringValidationError(ValueError):
    """Raised when category evaluation data is missing, malformed, or out of range."""


class ScoringServiceProtocol(Protocol):
    """Dependency-injection contract for resume scoring."""

    def score_resume(
        self,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
    ) -> int:
        """Compute and return only the integer match score (0-100)."""
        ...


def _validate_percentage(value: Any, category_name: str) -> int:
    """Validate that a category percentage is an integer in [0, 100] (not bool)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ScoringValidationError(
            f"Category '{category_name}' match_percentage must be an integer."
        )
    if value < 0 or value > 100:
        raise ScoringValidationError(
            f"Category '{category_name}' match_percentage must be between 0 and 100."
        )
    return value


def compute_weighted_score(evaluation: GeminiEvaluationResult | Any) -> int:
    """Calculate the deterministic weighted integer score (0-100) using half-up rounding.

    Formula:
        final_score = (
            technical_percentage * 35 +
            responsibilities_percentage * 25 +
            experience_percentage * 20 +
            education_percentage * 10 +
            preferred_tools_percentage * 10
        ) / 100
    """
    if evaluation is None:
        raise ScoringValidationError("Evaluation data cannot be empty.")

    weighted_sum = 0
    for category_name, weight in CATEGORY_WEIGHTS.items():
        category = getattr(evaluation, category_name, None)
        if category is None:
            raise ScoringValidationError(
                f"Missing required evaluation category: '{category_name}'."
            )
        raw_percentage = getattr(category, "match_percentage", None)
        percentage = _validate_percentage(raw_percentage, category_name)
        weighted_sum += percentage * weight

    exact_score = Decimal(weighted_sum) / Decimal(100)
    rounded_score = int(exact_score.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return max(0, min(100, rounded_score))


class ScoringEngine:
    """Production scoring orchestrator backed by GeminiService."""

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self._gemini_service = gemini_service or GeminiService()

    def score_resume(
        self,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
    ) -> int:
        evaluation = self._gemini_service.evaluate_match(parsed_resume, parsed_jd)
        return compute_weighted_score(evaluation)


def get_scoring_service() -> ScoringServiceProtocol:
    """FastAPI dependency provider for the scoring service."""
    return ScoringEngine()
