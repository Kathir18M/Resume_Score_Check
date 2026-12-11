import React from 'react';

export function LoadingState() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm"
    >
      <div
        aria-hidden="true"
        className="h-9 w-9 animate-spin rounded-full border-4 border-slate-200 border-t-blue-600 border-r-violet-600"
      />
      <p className="text-sm font-medium text-slate-700">
        Analyzing resume against job description...
      </p>
    </div>
  );
}
