# ResumeMatch AI

An AI-powered resume and job description matching application. Upload a PDF or DOCX resume, paste a job description, and receive **only a numerical match score out of 100**.

---

## Features
- **PDF & DOCX Resume Parsing**: In-memory text extraction via PyMuPDF (`pymupdf`) and `python-docx` (no uploaded files saved to disk).
- **Document Validation**: Enforces `.pdf`/`.docx` extensions, matching MIME types, 5 MB file size limit, and rejects empty, corrupted, encrypted, or scanned/image-only PDFs.
- **Structured Job Description Processing**: Validates JD length and readability and extracts role title, mandatory/preferred skills, experience requirements, responsibilities, education, and technologies.
- **Evidence-Based Gemini Evaluation**: Uses the official `google-genai` SDK with structured JSON output (`GeminiEvaluationResult`) across five weighted categories, treating resume/JD content strictly as untrusted data.
- **Deterministic Weighted Scoring**: Computes the final `0–100` integer score in Python using `Decimal` with standard half-up rounding (`ROUND_HALF_UP`).
- **Focused SaaS UI**: Responsive React + TypeScript + Tailwind CSS interface displaying only `XX/100`, with drag-and-drop upload, accessible validation, loading state, and error handling.

---

## Architecture

```text
React + TypeScript (Vite)
        │  POST /api/v1/score (multipart/form-data: resume, job_description)
        ▼
FastAPI Router (backend/app/api/routes.py)
        ├─► JD Processor (jd_parser.py)
        ├─► Resume Parser (resume_parser.py — PyMuPDF / python-docx, in-memory)
        └─► Scoring Engine (scoring_engine.py)
                ├─► Gemini Service (gemini_service.py — 5 independent category scores)
                └─► Deterministic Weighted Calculator (35/25/20/10/10, ROUND_HALF_UP)
        │
        ▼
JSON Response: {"score": <int 0..100>}
```

---

## Tech Stack
- **Backend**: Python 3.11+, FastAPI, Uvicorn, Pydantic, `pydantic-settings`, `google-genai`, PyMuPDF (`pymupdf`), `python-docx`, Pytest, HTTPX
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Vitest, React Testing Library

---

## Installation

### 1. Clone and Configure Environment
Copy `.env.example` to `.env` in the repository root and add your Gemini API key:

```powershell
copy .env.example .env
```

Edit `.env`:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
VITE_API_BASE_URL=http://localhost:8000
```

> **Security Note:** Never commit `.env`, API keys, or real candidate resumes to version control.

### 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Frontend Setup
```powershell
cd frontend
npm install
```

---

## Running the Application

Run the backend and frontend in two separate terminals:

**Terminal 1 — Backend (http://localhost:8000):**
```powershell
cd backend
uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Frontend (http://localhost:5173):**
```powershell
cd frontend
npm run dev
```

---

## API Documentation

### `GET /health`
Returns application health status.
- **Response (`200 OK`)**:
  ```json
  {"status": "ok"}
  ```

### `POST /api/v1/score`
Evaluates an uploaded PDF/DOCX resume against a job description and returns only the integer match score (`0–100`).
- **Request (`multipart/form-data`)**:
  - `resume`: `.pdf` or `.docx` file (max 5 MB)
  - `job_description`: non-empty string (max 20,000 characters)
- **Success Response (`200 OK`)**:
  ```json
  {"score": 85}
  ```
- **Error Responses**:
  - `400 Bad Request`: Empty/invalid JD, unsupported file format, MIME mismatch, empty file, corrupted/encrypted/scanned PDF.
  - `413 Request Entity Too Large`: Resume exceeds 5 MB.
  - `422 Unprocessable Entity`: Missing required form fields.
  - `429 Too Many Requests`: Gemini API rate limit reached.
  - `502 Bad Gateway`: Invalid or malformed AI evaluation response.
  - `503 Service Unavailable`: Missing/invalid `GEMINI_API_KEY` or transient AI service outage.
  - `504 Gateway Timeout`: Gemini API request timed out.

---

## Testing Commands

**Backend (Pytest):**
```powershell
cd backend
pytest -v
```

**Frontend (TypeScript build + Vitest):**
```powershell
cd frontend
npm run build
npm test
```

---

## Limitations
- **Scanned / Image-Only PDFs**: OCR is not supported. Scanned or image-only PDFs are detected and rejected with an error; users must upload a text-based PDF or DOCX file.
- **AI Score Variability**: While the final weighted aggregation (`35/25/20/10/10` with `ROUND_HALF_UP`) is strictly deterministic and temperature is set to `0.0`, underlying LLM category assessments from Gemini may still exhibit minor non-determinism across model versions or runs.
- **Single-Score Output**: By design, the system outputs only the numerical score (`XX/100`) without category breakdowns, feedback, or explanations.
- **Unverified Resume Claims**: Scoring evaluates alignment based on text provided in the resume and cannot verify candidate truthfulness or real-world competence.
