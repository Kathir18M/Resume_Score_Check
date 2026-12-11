import React, { useId } from 'react';

export interface JobDescriptionProps {
  value: string;
  error?: string;
  disabled?: boolean;
  onChange: (value: string) => void;
  onBlur?: () => void;
}

export function JobDescription({
  value,
  error,
  disabled = false,
  onChange,
  onBlur,
}: JobDescriptionProps) {
  const textareaId = useId();
  const counterId = useId();
  const errorId = useId();

  const characterCount = value.length;

  return (
    <section className="space-y-2">
      <div className="flex items-center justify-between">
        <label
          htmlFor={textareaId}
          className="block text-sm font-semibold text-slate-800"
        >
          Job Description <span className="text-violet-600" aria-hidden="true">*</span>
        </label>
        <span id={counterId} className="text-xs tabular-nums text-slate-500">
          {characterCount.toLocaleString()} {characterCount === 1 ? 'character' : 'characters'}
        </span>
      </div>

      <textarea
        id={textareaId}
        rows={8}
        required
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
        placeholder="Paste the full job description, required skills, and responsibilities..."
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${counterId} ${errorId}` : counterId}
        className={[
          'w-full resize-y rounded-xl border bg-white px-4 py-3 text-sm leading-relaxed text-slate-900 placeholder:text-slate-400 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-500',
          error
            ? 'border-red-300 focus-visible:ring-red-500'
            : 'border-slate-300 hover:border-slate-400 focus-visible:border-blue-500 focus-visible:ring-blue-600',
        ].join(' ')}
      />

      {error && (
        <p id={errorId} role="alert" className="text-xs font-medium text-red-600">
          {error}
        </p>
      )}
    </section>
  );
}
