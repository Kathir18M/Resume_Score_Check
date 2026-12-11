export interface MatchScoreResponse {
  score: number;
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/$/, '');

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data: unknown = await response.json();
    if (
      typeof data === 'object' &&
      data !== null &&
      'detail' in data &&
      typeof (data as { detail: unknown }).detail === 'string'
    ) {
      return (data as { detail: string }).detail;
    }
  } catch {
    // Ignore JSON parse failures and fall back to status text.
  }

  return response.statusText || 'Unable to process your request. Please try again.';
}

export async function scoreResume(
  resumeFile: File,
  jobDescription: string,
  signal?: AbortSignal
): Promise<MatchScoreResponse> {
  const formData = new FormData();
  formData.append('resume', resumeFile);
  formData.append('job_description', jobDescription.trim());

  const response = await fetch(`${API_BASE_URL}/api/v1/score`, {
    method: 'POST',
    body: formData,
    signal,
  });

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(message, response.status);
  }

  const data: unknown = await response.json();
  if (
    typeof data !== 'object' ||
    data === null ||
    !('score' in data) ||
    typeof (data as { score: unknown }).score !== 'number' ||
    Number.isNaN((data as { score: number }).score)
  ) {
    throw new ApiError('Received an invalid score response from the server.', 502);
  }

  return { score: (data as { score: number }).score };
}
