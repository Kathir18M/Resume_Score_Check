"""Google Gemini API client wrapper using the official google-genai SDK."""

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.core.prompts import MATCH_SCORING_SYSTEM_PROMPT, build_evaluation_prompt
from app.schemas.scoring import (
    GeminiEvaluationResult,
    ParsedJobDescription,
    ParsedResume,
)

logger = logging.getLogger(__name__)

_TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}


class _GeminiCategorySchema(BaseModel):
    """Schema-safe model for Gemini structured JSON output (no JSON-schema range facets)."""

    match_percentage: int
    evidence: str
    missing_evidence: list[str]


class _GeminiEvaluationSchema(BaseModel):
    """Schema-safe 5-category model passed to Gemini response_schema."""

    core_skills: _GeminiCategorySchema
    responsibilities_alignment: _GeminiCategorySchema
    experience_and_projects: _GeminiCategorySchema
    education_and_certifications: _GeminiCategorySchema
    preferred_skills_and_tools: _GeminiCategorySchema


class GeminiServiceError(Exception):
    """Safe application-level error raised when Gemini evaluation fails."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.status_code = status_code


class GeminiService:
    """Service responsible for evaluating resume-to-JD alignment via Gemini."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
        client: Any | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self.model = (model if model is not None else settings.gemini_model).strip()
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.gemini_timeout_seconds
        )
        self.max_retries = (
            max_retries if max_retries is not None else settings.gemini_max_retries
        )
        self._client = client
        self._sleep = sleep_fn

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client

        if not self.api_key:
            raise GeminiServiceError(
                "AI scoring service is not configured.",
                status_code=503,
            )

        timeout_ms = max(1000, int(self.timeout_seconds * 1000))
        self._client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        return self._client

    @staticmethod
    def _parse_and_validate_response(response: Any) -> GeminiEvaluationResult:
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, GeminiEvaluationResult):
            return parsed
        if isinstance(parsed, BaseModel):
            return GeminiEvaluationResult.model_validate(parsed.model_dump())
        if isinstance(parsed, dict):
            return GeminiEvaluationResult.model_validate(parsed)

        raw_text = getattr(response, "text", None)
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise ValueError("Empty response received from Gemini.")

        return GeminiEvaluationResult.model_validate_json(raw_text.strip())

    def _resolve_fallback_models(self, client: Any) -> list[str]:
        """Return candidate Gemini models to try if the configured model returns 404."""
        candidates: list[str] = []
        try:
            for m in client.models.list():
                name = getattr(m, "name", "") or ""
                if "gemini" not in name.lower():
                    continue
                actions = getattr(m, "supported_actions", None)
                if actions and "generateContent" not in actions:
                    continue
                short_name = name.removeprefix("models/")
                if short_name and short_name != self.model and short_name not in candidates:
                    candidates.append(short_name)
        except Exception:
            pass

        # Prioritize flash models first, then append standard defaults if not already listed.
        flash_first = [c for c in candidates if "flash" in c.lower()]
        others = [c for c in candidates if "flash" not in c.lower()]
        ordered = flash_first + others

        for default_model in (
            "gemini-2.0-flash",
            "gemini-2.5-flash",
            "gemini-1.5-flash",
            "gemini-2.0-flash-lite",
        ):
            if default_model != self.model and default_model not in ordered:
                ordered.append(default_model)

        return ordered[:5]

    def evaluate_match(
        self,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
    ) -> GeminiEvaluationResult:
        """Evaluate resume against JD across 5 independent categories."""
        client = self._get_client()
        prompt = build_evaluation_prompt(parsed_resume, parsed_jd)
        config = types.GenerateContentConfig(
            system_instruction=MATCH_SCORING_SYSTEM_PROMPT,
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=_GeminiEvaluationSchema,
        )

        last_error: GeminiServiceError | None = None
        fallback_attempted = False

        for attempt in range(self.max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config,
                )
                return self._parse_and_validate_response(response)
            except (TimeoutError, httpx.TimeoutException) as exc:
                logger.warning(
                    "Gemini request timed out on attempt %d/%d (%s)",
                    attempt + 1,
                    self.max_retries + 1,
                    type(exc).__name__,
                )
                last_error = GeminiServiceError(
                    "AI scoring service timed out. Please try again.",
                    status_code=504,
                )
            except genai_errors.APIError as exc:
                code = getattr(exc, "code", None)
                api_msg = str(getattr(exc, "message", "") or "")
                logger.warning(
                    "Gemini APIError on attempt %d/%d (status=%s, message=%s)",
                    attempt + 1,
                    self.max_retries + 1,
                    code,
                    api_msg[:200],
                )
                if code == 429:
                    last_error = GeminiServiceError(
                        "AI scoring service is currently rate-limited. Please try again shortly.",
                        status_code=429,
                    )
                elif code in _TRANSIENT_STATUS_CODES:
                    last_error = GeminiServiceError(
                        "AI scoring service is temporarily unavailable. Please try again.",
                        status_code=503,
                    )
                elif code in {401, 403} or "api key" in api_msg.lower():
                    raise GeminiServiceError(
                        "AI scoring service authentication failed. Please check GEMINI_API_KEY in .env.",
                        status_code=503,
                    ) from exc
                elif code == 404:
                    if not fallback_attempted:
                        fallback_attempted = True
                        fallback_models = self._resolve_fallback_models(client)
                        logger.warning(
                            "Model '%s' returned 404. Trying fallbacks: %s",
                            self.model,
                            fallback_models,
                        )
                        for fallback_model in fallback_models:
                            try:
                                response = client.models.generate_content(
                                    model=fallback_model,
                                    contents=prompt,
                                    config=config,
                                )
                                result = self._parse_and_validate_response(response)
                                self.model = fallback_model
                                return result
                            except genai_errors.APIError as retry_exc:
                                logger.warning(
                                    "Fallback model '%s' failed (status=%s, message=%s)",
                                    fallback_model,
                                    getattr(retry_exc, "code", None),
                                    str(getattr(retry_exc, "message", "") or "")[:150],
                                )
                                continue
                            except Exception as retry_exc:
                                logger.warning(
                                    "Fallback model '%s' failed (%s)",
                                    fallback_model,
                                    type(retry_exc).__name__,
                                )
                                continue
                    raise GeminiServiceError(
                        f"Configured Gemini model '{self.model}' was not found.",
                        status_code=502,
                    ) from exc
                else:
                    raise GeminiServiceError(
                        "AI scoring service could not process the request.",
                        status_code=502,
                    ) from exc
            except (ValidationError, ValueError) as exc:
                logger.warning(
                    "Malformed Gemini JSON output on attempt %d/%d (%s)",
                    attempt + 1,
                    self.max_retries + 1,
                    type(exc).__name__,
                )
                last_error = GeminiServiceError(
                    "AI scoring service returned an invalid evaluation format.",
                    status_code=502,
                )
            except Exception as exc:
                logger.error("Unexpected Gemini client failure: %s", type(exc).__name__)
                raise GeminiServiceError(
                    "AI scoring service is temporarily unavailable.",
                    status_code=503,
                ) from exc

            if attempt < self.max_retries:
                self._sleep(0.5 * (2**attempt))

        assert last_error is not None
        raise last_error
