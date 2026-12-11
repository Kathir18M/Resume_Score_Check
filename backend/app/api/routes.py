import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.schemas.scoring import HealthResponse, MatchScoreResponse
from app.services.gemini_service import GeminiServiceError
from app.services.jd_parser import parse_job_description
from app.services.resume_parser import parse_resume_document
from app.services.scoring_engine import (
    ScoringServiceProtocol,
    ScoringValidationError,
    get_scoring_service,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Return application health status."""
    return HealthResponse(status="ok")


@router.post(
    "/api/v1/score",
    response_model=MatchScoreResponse,
    tags=["scoring"],
)
async def score_resume(
    resume: UploadFile = File(...),
    job_description: str = Form(...),
    scoring_service: ScoringServiceProtocol = Depends(get_scoring_service),
) -> MatchScoreResponse:
    """Parse resume + JD in memory and return only the numerical match score (0-100)."""
    try:
        parsed_jd = parse_job_description(job_description)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    try:
        file_bytes = await resume.read()
    finally:
        await resume.close()

    try:
        parsed_resume = parse_resume_document(
            file_bytes=file_bytes,
            filename=resume.filename,
            content_type=resume.content_type,
        )
    except OverflowError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    try:
        score = scoring_service.score_resume(
            parsed_resume=parsed_resume,
            parsed_jd=parsed_jd,
        )
        return MatchScoreResponse(score=score)
    except GeminiServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        ) from exc
    except ScoringValidationError as exc:
        logger.warning("Scoring validation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI scoring service returned invalid evaluation data.",
        ) from exc
    except Exception as exc:
        # Log only safe metadata; never log resume contents or API keys.
        logger.error("Unexpected scoring failure: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal error occurred while scoring the resume.",
        ) from exc
