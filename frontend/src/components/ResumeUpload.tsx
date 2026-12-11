import React, { useId, useRef, useState } from 'react';

export const MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB

const ALLOWED_EXTENSIONS = ['.pdf', '.docx'];
const ALLOWED_MIME_TYPES = new Set([
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
]);

export interface ResumeUploadProps {
  file: File | null;
  error?: string;
  disabled?: boolean;
  onFileChange: (file: File | null, validationError?: string) => void;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  const kb = bytes / 1024;
  if (kb < 1024) {
    return `${kb.toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function validateResumeFile(file: File): string | null {
  const lowerName = file.name.toLowerCase();
  const hasAllowedExtension = ALLOWED_EXTENSIONS.some((ext) =>
    lowerName.endsWith(ext)
  );
  const hasAllowedMime =
    file.type === '' || ALLOWED_MIME_TYPES.has(file.type);

  if (!hasAllowedExtension && !hasAllowedMime) {
    return 'Unsupported file format. Please upload a PDF or DOCX file.';
  }

  if (file.size === 0) {
    return 'The selected file is empty. Please choose a valid resume.';
  }

  if (file.size > MAX_RESUME_SIZE_BYTES) {
    return 'File size exceeds the 5 MB limit. Please upload a smaller file.';
  }

  return null;
}

export function ResumeUpload({
  file,
  error,
  disabled = false,
  onFileChange,
}: ResumeUploadProps) {
  const inputId = useId();
  const errorId = useId();
  const helpId = useId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleSelectedFile = (candidate: File | null) => {
    if (!candidate) return;
    const validationError = validateResumeFile(candidate);
    if (validationError) {
      onFileChange(null, validationError);
      return;
    }
    onFileChange(candidate, undefined);
  };

  const handleInputChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const selected = event.target.files?.[0] ?? null;
    handleSelectedFile(selected);
    // Reset input value so re-selecting the same file triggers onChange.
    event.target.value = '';
  };

  const handleDragOver = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    if (!disabled) {
      setIsDragging(true);
    }
  };

  const handleDragLeave = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    if (disabled) return;
    const droppedFile = event.dataTransfer.files?.[0] ?? null;
    handleSelectedFile(droppedFile);
  };

  const handleBrowseClick = () => {
    if (!disabled) {
      fileInputRef.current?.click();
    }
  };

  const handleDropZoneKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (disabled) return;
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      fileInputRef.current?.click();
    }
  };

  const handleRemove = () => {
    if (disabled) return;
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
    onFileChange(null, undefined);
  };

  return (
    <section className="space-y-2">
      <div className="flex items-center justify-between">
        <label
          htmlFor={inputId}
          className="block text-sm font-semibold text-slate-800"
        >
          Resume <span className="text-violet-600" aria-hidden="true">*</span>
        </label>
        <span id={helpId} className="text-xs text-slate-500">
          PDF or DOCX, max 5 MB
        </span>
      </div>

      <input
        ref={fileInputRef}
        id={inputId}
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        onChange={handleInputChange}
        disabled={disabled}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${helpId} ${errorId}` : helpId}
        className="sr-only"
      />

      {!file ? (
        <div
          role="button"
          tabIndex={disabled ? -1 : 0}
          aria-label="Upload resume file. Press Enter or Space to browse, or drag and drop a PDF or DOCX file."
          aria-disabled={disabled}
          onClick={handleBrowseClick}
          onKeyDown={handleDropZoneKeyDown}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={[
            'flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2',
            disabled ? 'cursor-not-allowed opacity-60' : '',
            isDragging
              ? 'border-violet-500 bg-violet-50/70'
              : error
              ? 'border-red-300 bg-red-50/40 hover:border-red-400'
              : 'border-slate-300 bg-slate-50/60 hover:border-blue-400 hover:bg-blue-50/40',
          ].join(' ')}
        >
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-gradient-to-br from-blue-50 to-violet-100 text-blue-600">
            <svg
              className="h-5 w-5"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
          </div>
          <p className="text-sm font-medium text-slate-700">
            Drag and drop your resume here, or{' '}
            <span className="text-blue-600 underline decoration-blue-300 underline-offset-2">
              browse
            </span>
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Supports PDF and DOCX up to 5 MB
          </p>
        </div>
      ) : (
        <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
              <svg
                className="h-5 w-5"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <polyline points="14 2 14 8 20 8" />
              </svg>
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-slate-900">
                {file.name}
              </p>
              <p className="text-xs text-slate-500">{formatFileSize(file.size)}</p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={handleBrowseClick}
              disabled={disabled}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:border-blue-300 hover:text-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Replace
            </button>
            <button
              type="button"
              onClick={handleRemove}
              disabled={disabled}
              className="rounded-lg border border-transparent px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-red-50 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Remove
            </button>
          </div>
        </div>
      )}

      {error && (
        <p id={errorId} role="alert" className="text-xs font-medium text-red-600">
          {error}
        </p>
      )}
    </section>
  );
}
