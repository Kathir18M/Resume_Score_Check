import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { MatchScore } from './components/MatchScore';
import { MAX_RESUME_SIZE_BYTES, validateResumeFile } from './components/ResumeUpload';
import * as api from './services/api';

describe('ResumeUpload validation', () => {
  it('accepts valid PDF and DOCX files under 5 MB', () => {
    const pdf = new File(['resume content'], 'resume.pdf', {
      type: 'application/pdf',
    });
    const docx = new File(['resume content'], 'resume.docx', {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    });

    expect(validateResumeFile(pdf)).toBeNull();
    expect(validateResumeFile(docx)).toBeNull();
  });

  it('rejects unsupported file formats and files larger than 5 MB', () => {
    const txt = new File(['hello'], 'resume.txt', { type: 'text/plain' });
    expect(validateResumeFile(txt)).toContain('Unsupported file format');

    const oversized = new File(
      [new Uint8Array(MAX_RESUME_SIZE_BYTES + 1)],
      'large.pdf',
      { type: 'application/pdf' }
    );
    expect(validateResumeFile(oversized)).toContain('5 MB');
  });
});

describe('MatchScore', () => {
  it('renders only the numerical score in XX/100 format', () => {
    render(<MatchScore score={87} />);
    expect(screen.getByText('Match Score')).toBeTruthy();
    expect(screen.getByText(/87/)).toBeTruthy();
    expect(screen.getByText('/100')).toBeTruthy();
  });
});

describe('App form validation and submission', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows validation errors when submitting empty inputs', () => {
    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /analyze match/i }));

    expect(screen.getByText(/please upload a pdf or docx resume/i)).toBeTruthy();
    expect(
      screen.getByText(/please paste a job description to compare/i)
    ).toBeTruthy();
  });

  it('submits FormData via scoreResume and prevents duplicate submissions', async () => {
    let resolveRequest!: (value: api.MatchScoreResponse) => void;
    const scoreSpy = vi.spyOn(api, 'scoreResume').mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveRequest = resolve;
        })
    );

    const { container } = render(<App />);

    const fileInput = container.querySelector(
      'input[type="file"]'
    ) as HTMLInputElement;
    const file = new File(['pdf bytes'], 'candidate.pdf', {
      type: 'application/pdf',
    });
    fireEvent.change(fileInput, { target: { files: [file] } });

    const textarea = screen.getByLabelText(/job description/i);
    fireEvent.change(textarea, {
      target: { value: 'Looking for a React and Python engineer.' },
    });

    const submitButton = screen.getByRole('button', {
      name: /analyze match/i,
    });
    fireEvent.click(submitButton);
    fireEvent.click(submitButton);

    expect(scoreSpy).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('status')).toBeTruthy();

    resolveRequest({ score: 92 });

    await waitFor(() => {
      expect(screen.getByText(/92/)).toBeTruthy();
    });
    expect(screen.getByText('/100')).toBeTruthy();
  });
});
