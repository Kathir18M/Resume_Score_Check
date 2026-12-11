from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str = Field(..., description="Application health status")


class MatchScoreResponse(BaseModel):
    """Output schema containing only the numerical match score out of 100."""

    score: int = Field(..., ge=0, le=100, description="Numerical match score (0-100)")


class ResumeSections(BaseModel):
    """Explicitly extracted resume sections (never inferred)."""

    skills: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    internships: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)


class ParsedResume(BaseModel):
    """Normalized structured representation of an uploaded resume."""

    file_type: str = Field(..., description="Validated file extension (.pdf or .docx)")
    raw_text: str = Field(..., min_length=1, description="Normalized extracted text")
    sections: ResumeSections = Field(default_factory=ResumeSections)


class ParsedJobDescription(BaseModel):
    """Normalized structured representation of a job description."""

    raw_text: str = Field(..., min_length=1, description="Normalized JD text")
    role_title: str | None = Field(default=None)
    mandatory_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    experience_requirements: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    education_and_certifications: list[str] = Field(default_factory=list)
    tools_and_technologies: list[str] = Field(default_factory=list)


class CategoryEvaluation(BaseModel):
    """Internal per-category evaluation returned by Gemini (never exposed to frontend)."""

    match_percentage: int = Field(..., ge=0, le=100)
    evidence: str = Field(..., min_length=1)
    missing_evidence: list[str] = Field(default_factory=list)


class GeminiEvaluationResult(BaseModel):
    """Structured 5-category evaluation returned by Gemini."""

    core_skills: CategoryEvaluation
    responsibilities_alignment: CategoryEvaluation
    experience_and_projects: CategoryEvaluation
    education_and_certifications: CategoryEvaluation
    preferred_skills_and_tools: CategoryEvaluation
