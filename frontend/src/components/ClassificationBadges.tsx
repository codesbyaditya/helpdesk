const LANGUAGE_LABELS: Record<string, string> = {
  en: 'English',
  english: 'English',
  hi: 'Hindi',
  hindi: 'Hindi',
  bn: 'Bangla',
  bangla: 'Bangla',
  hinglish: 'Hinglish',
  banglish: 'Banglish',
};

const SCRIPT_LABELS: Record<string, string> = {
  latin: 'Latin',
  devanagari: 'Devanagari',
  bengali: 'Bengali',
  mixed: 'Mixed',
};

const CATEGORY_LABELS: Record<string, string> = {
  billing: 'Billing',
  technical: 'Technical',
  security_incident: 'Security',
  account: 'Account',
  other: 'Other',
};

const URGENCY_STYLES: Record<string, { label: string; classes: string }> = {
  critical: {
    label: 'Critical',
    classes: 'border-rose-200 bg-rose-50 text-rose-800',
  },
  high: {
    label: 'High',
    classes: 'border-amber-200 bg-amber-50 text-amber-800',
  },
  medium: {
    label: 'Medium',
    classes: 'border-sky-200 bg-sky-50 text-sky-800',
  },
  low: {
    label: 'Low',
    classes: 'border-slate-200 bg-slate-50 text-slate-600',
  },
};

export function formatLanguageScript(
  language: string | null,
  script: string | null
): string | null {
  if (!language) return null;
  const langLabel = LANGUAGE_LABELS[language.toLowerCase()] ?? language;
  if (!script) return langLabel;
  const scriptLabel = SCRIPT_LABELS[script.toLowerCase()] ?? script;
  return `${langLabel} · ${scriptLabel}`;
}

export function LanguageBadge({
  language,
  script,
}: {
  language: string | null;
  script: string | null;
}) {
  const label = formatLanguageScript(language, script);
  if (!label) return null;
  return (
    <span className="inline-flex items-center rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
      {label}
    </span>
  );
}

export function CategoryBadge({ category }: { category: string | null }) {
  if (!category) return null;
  const label = CATEGORY_LABELS[category] ?? category;
  return (
    <span className="inline-flex items-center rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
      {label}
    </span>
  );
}

export function UrgencyBadge({ urgency }: { urgency: string | null }) {
  if (!urgency) return null;
  const cfg = URGENCY_STYLES[urgency.toLowerCase()] ?? URGENCY_STYLES.medium;
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-medium ${cfg.classes}`}
    >
      {cfg.label}
    </span>
  );
}

export function ConfidenceBadge({
  score,
  threshold = 0.75,
}: {
  score: number | null;
  threshold?: number;
}) {
  if (score === null || score === undefined) return null;
  const pct = Math.round(score * 100);
  const isLow = score < threshold;
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium tabular-nums ${
        isLow
          ? 'border-amber-300 bg-amber-50 text-amber-800'
          : 'border-slate-200 bg-slate-50 text-slate-600'
      }`}
      title={
        isLow
          ? `Below ${Math.round(threshold * 100)}% threshold (routed to Triage)`
          : `Classification confidence ${pct}%`
      }
    >
      {pct}%{isLow ? ' · Low' : ''}
    </span>
  );
}
