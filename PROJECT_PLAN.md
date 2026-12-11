# ResumeMatch AI — Project Plan

## Objective
Build an AI-powered resume and job description matching application. A user uploads a PDF or DOCX resume and pastes a job description. The backend extracts text, evaluates alignment via the Google Gemini API (`google-genai`), computes a deterministic weighted score in Python, and returns **only a numerical match score out of 100**.

---

## Completed Development Phases

### Phase 0: Project Scaffolding & Environment Setup — Completed
- Established modular `frontend/` and `backend/` directory structure.
- Configured `.gitignore`, `.env.example`, `backend/requirements.txt`, `backend/pyproject.toml`, and `frontend/package.json`.

### Phase 1: Frontend Development — Completed
- Built responsive SaaS UI with React, TypeScript, Vite, and Tailwind CSS.
- Implemented `ResumeUpload.tsx` (PDF/DOCX, drag-and-drop, 5 MB limit, remove/replace), `JobDescription.tsx` (character counter, required validation), `LoadingState.tsx`, `MatchScore.tsx` (`XX/100` only), `App.tsx` (state, validation, duplicate-submission guard), and `services/api.ts`.
- Added Vitest unit tests in `frontend/src/App.test.tsx`.

### Phase 2: Backend Development — Completed
- Implemented FastAPI app (`main.py`) with CORS for the local React frontend and safe global error handling.
- Implemented `GET /health` and `POST /api/v1/score` (`multipart/form-data`) with Pydantic schemas and in-memory validation.

### Phase 3: Resume Parsing & Job Description Processing — Completed
- Implemented PDF extraction via PyMuPDF (`fitz`) and DOCX extraction via `python-docx` in `resume_parser.py`.
- Added detection for empty, corrupted, encrypted, and scanned/image-only PDFs.
- Implemented structured JD validation and extraction in `jd_parser.py`.

### Phase 4: Gemini AI Integration — Completed
- Implemented `GeminiService` using the official `google-genai` SDK with `GEMINI_API_KEY` and `GEMINI_MODEL` from environment config.
- Configured structured JSON output across 5 independent categories with untrusted-data prompt isolation, bounded retries, timeout handling, and rate-limit handling.

### Phase 5: Deterministic Weighted Scoring Engine — Completed
- Implemented `compute_weighted_score` in `scoring_engine.py` using `Decimal` and `ROUND_HALF_UP` with weights `35 / 25 / 20 / 10 / 10`.
- Enforced strict integer (`0–100`) validation and unit tested boundary/fractional/invalid cases.

### Phase 6: Frontend & Backend Integration — Completed
- Connected React `FormData` submission to FastAPI `POST /api/v1/score`, verified error propagation, score clearing on resubmission, and end-to-end mocked pipeline tests.

### Phase 7: Final Quality Assurance & Delivery — Completed
- Removed temporary stub scoring logic from `scoring_engine.py`.
- Audited `.env.example`, `.gitignore`, API response shape (`{"score": integer}`), and UI output (`XX/100` only).
- Updated `README.md` and `PROJECT_PLAN.md` with full documentation, testing commands, and limitations.
