import React, { useRef, useState } from 'react';
import { ResumeUpload, validateResumeFile } from './components/ResumeUpload';
import { JobDescription } from './components/JobDescription';
import { MatchScore } from './components/MatchScore';
import { LoadingState } from './components/LoadingState';
import { ApiError, scoreResume } from './services/api';

export function App() {
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [jobDescription, setJobDescription] = useState<string>('');
  const [resumeError, setResumeError] = useState<string | undefined>(undefined);
  const [jdError, setJdError] = useState<string | undefined>(undefined);
  const [apiError, setApiError] = useState<string | null>(null);
  const [score, setScore] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);

  const isSubmittingRef = useRef<boolean>(false);

  const validateJobDescription = (value: string): string | undefined => {
    if (!value.trim()) {
      return 'Please paste a job description to compare against your resume.';
    }
    return undefined;
  };

  const handleFileChange = (file: File | null, validationError?: string) => {
    setResumeFile(file);
    setResumeError(validationError);
    setApiError(null);
    setScore(null);
  };

  const handleJobDescriptionChange = (value: string) => {
    setJobDescription(value);
    if (jdError && value.trim()) {
      setJdError(undefined);
    }
    setApiError(null);
  };

  const handleJobDescriptionBlur = () => {
    if (jobDescription.length > 0) {
      setJdError(validateJobDescription(jobDescription));
    }
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    // Guard against duplicate submissions while a request is in flight.
    if (isSubmittingRef.current || isLoading) {
      return;
    }

    const nextResumeError = resumeFile
      ? validateResumeFile(resumeFile) ?? undefined
      : 'Please upload a PDF or DOCX resume.';
    const nextJdError = validateJobDescription(jobDescription);

    setResumeError(nextResumeError);
    setJdError(nextJdError);
    setApiError(null);

    if (nextResumeError || nextJdError || !resumeFile) {
      return;
    }

    isSubmittingRef.current = true;
    setIsLoading(true);
    setScore(null);

    try {
      const result = await scoreResume(resumeFile, jobDescription);
      setScore(result.score);
    } catch (error) {
      if (error instanceof ApiError) {
        setApiError(error.message);
      } else if (error instanceof Error) {
        setApiError(
          'Unable to reach the scoring service. Please verify the backend is running and try again.'
        );
      } else {
        setApiError('An unexpected error occurred. Please try again.');
      }
    } finally {
      isSubmittingRef.current = false;
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8 sm:px-6 sm:py-12">
      <main className="mx-auto max-w-2xl space-y-6">
        <header className="space-y-2 text-center sm:text-left">
          <div className="inline-flex items-center gap-2 rounded-full border border-blue-100 bg-white px-3 py-1 text-xs font-medium text-blue-700 shadow-sm">
            <span className="h-2 w-2 rounded-full bg-violet-600" aria-hidden="true" />
            ResumeMatch AI
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
            Resume Match Score
          </h1>
          <p className="text-sm leading-relaxed text-slate-600 sm:text-base">
            Upload your resume and paste a job description to calculate your match score out of 100.
          </p>
        </header>

        <form
          onSubmit={handleSubmit}
          noValidate
          className="space-y-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-8"
        >
          <ResumeUpload
            file={resumeFile}
            error={resumeError}
            disabled={isLoading}
            onFileChange={handleFileChange}
          />

          <JobDescription
            value={jobDescription}
            error={jdError}
            disabled={isLoading}
            onChange={handleJobDescriptionChange}
            onBlur={handleJobDescriptionBlur}
          />

          {apiError && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            >
              {apiError}
            </div>
          )}

          <div className="flex flex-col gap-3 pt-1 sm:flex-row sm:items-center sm:justify-end">
            <button
              type="submit"
              disabled={isLoading}
              className="inline-flex w-full items-center justify-center rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition-all hover:from-blue-700 hover:to-violet-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto"
            >
              {isLoading ? 'Analyzing...' : 'Analyze Match'}
            </button>
          </div>
        </form>

        {isLoading && <LoadingState />}
        {!isLoading && score !== null && <MatchScore score={score} />}
      </main>
    </div>
  );
}

export default App;
