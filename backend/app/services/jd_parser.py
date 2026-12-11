"""Job description validation, normalization, and structured extraction."""

import re

from app.core.config import settings
from app.schemas.scoring import ParsedJobDescription

_BULLET_PATTERN = re.compile(r"^[\s\u2022\u25aa\u25cf\u25cb\-\*\u2013\u2014]+")
_MULTI_SPACE_PATTERN = re.compile(r"[ \t]+")
_EXPERIENCE_PATTERN = re.compile(
    r"\b\d+\s*(?:\+|to|\-)?\s*\d*\s*years?\b", re.IGNORECASE
)
_EDUCATION_PATTERN = re.compile(
    r"\b(?:bachelor|master|phd|doctorate|b\.s\.|m\.s\.|b\.tech|m\.tech|degree|certification|certified|diploma)\b",
    re.IGNORECASE,
)
_ROLE_PREFIX_PATTERN = re.compile(
    r"^(?:role|job title|title|position)\s*:\s*(.+)$", re.IGNORECASE
)

_SECTION_MAP: dict[str, str] = {
    "required skills": "mandatory",
    "mandatory skills": "mandatory",
    "must have": "mandatory",
    "requirements": "mandatory",
    "required qualifications": "mandatory",
    "qualifications": "mandatory",
    "preferred skills": "preferred",
    "preferred qualifications": "preferred",
    "nice to have": "preferred",
    "bonus": "preferred",
    "desired skills": "preferred",
    "responsibilities": "responsibilities",
    "key responsibilities": "responsibilities",
    "duties": "responsibilities",
    "what you'll do": "responsibilities",
    "what you will do": "responsibilities",
    "education": "education",
    "certifications": "education",
    "education and certifications": "education",
}

_KNOWN_TECH_KEYWORDS: tuple[str, ...] = (
    "Python",
    "TypeScript",
    "JavaScript",
    "React",
    "Next.js",
    "Vite",
    "Tailwind CSS",
    "FastAPI",
    "Django",
    "Flask",
    "Node.js",
    "Java",
    "Go",
    "Rust",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Terraform",
    "Git",
    "Pytest",
    "Vitest",
    "GraphQL",
    "REST",
    "PyTorch",
    "TensorFlow",
    "Gemini",
)


def validate_and_normalize_jd(raw_text: str) -> str:
    """Normalize and validate pasted job description text."""
    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_MULTI_SPACE_PATTERN.sub(" ", line).strip() for line in cleaned.split("\n")]
    normalized = "\n".join(line for line in lines if line).strip()

    if not normalized:
        raise ValueError("Job description cannot be empty.")

    if not any(ch.isalnum() for ch in normalized):
        raise ValueError("Job description must contain readable text.")

    if len(normalized) > settings.max_jd_length:
        raise ValueError(
            f"Job description exceeds the maximum length of {settings.max_jd_length} characters."
        )

    return normalized


def _extract_role_title(lines: list[str]) -> str | None:
    for line in lines[:5]:
        match = _ROLE_PREFIX_PATTERN.match(line)
        if match:
            return match.group(1).strip()

    if lines:
        first = lines[0]
        heading_key = first.rstrip(":").strip().lower()
        if (
            heading_key not in _SECTION_MAP
            and 2 <= len(first.split()) <= 8
            and not first.endswith(".")
        ):
            return first

    return None


def _extract_tools_and_technologies(text: str) -> list[str]:
    found: list[str] = []
    for tech in _KNOWN_TECH_KEYWORDS:
        pattern = re.compile(rf"(?<!\w){re.escape(tech)}(?!\w)", re.IGNORECASE)
        if pattern.search(text):
            found.append(tech)
    return found


def parse_job_description(raw_text: str) -> ParsedJobDescription:
    """Validate and extract structured requirements from a job description."""
    normalized = validate_and_normalize_jd(raw_text)
    lines = [line.strip() for line in normalized.splitlines() if line.strip()]

    role_title = _extract_role_title(lines)
    mandatory_skills: list[str] = []
    preferred_skills: list[str] = []
    experience_requirements: list[str] = []
    responsibilities: list[str] = []
    education_and_certifications: list[str] = []

    current_section: str | None = None

    for line in lines:
        heading_key = line.rstrip(":").strip().lower()
        if heading_key in _SECTION_MAP:
            current_section = _SECTION_MAP[heading_key]
            continue

        clean_item = _BULLET_PATTERN.sub("", line).strip()
        if not clean_item:
            continue

        if _EXPERIENCE_PATTERN.search(clean_item):
            experience_requirements.append(clean_item)

        if _EDUCATION_PATTERN.search(clean_item):
            education_and_certifications.append(clean_item)

        if current_section == "mandatory":
            mandatory_skills.append(clean_item)
        elif current_section == "preferred":
            preferred_skills.append(clean_item)
        elif current_section == "responsibilities":
            responsibilities.append(clean_item)
        elif current_section == "education" and clean_item not in education_and_certifications:
            education_and_certifications.append(clean_item)

    tools_and_technologies = _extract_tools_and_technologies(normalized)

    return ParsedJobDescription(
        raw_text=normalized,
        role_title=role_title,
        mandatory_skills=mandatory_skills,
        preferred_skills=preferred_skills,
        experience_requirements=experience_requirements,
        responsibilities=responsibilities,
        education_and_certifications=education_and_certifications,
        tools_and_technologies=tools_and_technologies,
    )
