import React from 'react';

export interface MatchScoreProps {
  score: number;
}

export function MatchScore({ score }: MatchScoreProps) {
  const clampedScore = Math.max(0, Math.min(100, Math.round(score)));

  return (
    <section
      aria-live="polite"
      aria-label={`Resume match score: ${clampedScore} out of 100`}
      className="rounded-2xl border border-blue-100 bg-gradient-to-br from-blue-50/70 via-white to-violet-50/70 p-8 text-center shadow-sm"
    >
      <p className="text-xs font-semibold uppercase tracking-widest text-violet-700">
        Match Score
      </p>
      <p className="mt-3 text-5xl font-bold tracking-tight text-slate-900 tabular-nums sm:text-6xl">
        {clampedScore}
        <span className="text-3xl font-semibold text-slate-400 sm:text-4xl">
          /100
        </span>
      </p>
    </section>
  );
}
