import { Clock } from 'lucide-react';
import type { TicketStatus } from '../types/ticket';

function formatDuration(totalSeconds: number): string {
  const abs = Math.abs(totalSeconds);
  const days = Math.floor(abs / 86400);
  const hours = Math.floor((abs % 86400) / 3600);
  const mins = Math.max(1, Math.floor((abs % 3600) / 60));

  if (days >= 1) {
    return hours > 0 ? `${days}d ${hours}h` : `${days}d`;
  }
  if (hours >= 1) {
    return `${hours}h ${mins}m`;
  }
  return `${mins}m`;
}

export function SlaCountdownBadge({
  slaDueAt,
  status,
  resolvedAt,
  nowMs,
}: {
  slaDueAt: string | null;
  status: TicketStatus;
  resolvedAt?: string | null;
  nowMs: number;
}) {
  if (!slaDueAt) {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] font-medium text-slate-500">
        No SLA
      </span>
    );
  }

  const dueMs = new Date(slaDueAt).getTime();
  if (Number.isNaN(dueMs)) return null;

  if (status === 'resolved') {
    const endMs = resolvedAt ? new Date(resolvedAt).getTime() : nowMs;
    const met = endMs <= dueMs;
    return (
      <span
        className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium ${
          met
            ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
            : 'border-rose-200 bg-rose-50 text-rose-700'
        }`}
      >
        <Clock className="h-2.5 w-2.5" />
        {met ? 'SLA Met' : 'Resolved Late'}
      </span>
    );
  }

  const remainingSec = Math.floor((dueMs - nowMs) / 1000);
  if (remainingSec < 0) {
    return (
      <span
        className="inline-flex items-center gap-1 rounded border border-rose-200 bg-rose-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-rose-700 tabular-nums"
        title={`Overdue by ${formatDuration(remainingSec)}`}
      >
        <Clock className="h-2.5 w-2.5" />
        BREACHED ({formatDuration(remainingSec)} ago)
      </span>
    );
  }

  const isWarning = remainingSec <= 600; // < 10 minutes
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium tabular-nums ${
        isWarning
          ? 'border-amber-300 bg-amber-50 text-amber-800'
          : 'border-slate-200 bg-slate-50 text-slate-600'
      }`}
      title={`SLA due at ${new Date(dueMs).toLocaleString()}`}
    >
      <Clock className="h-2.5 w-2.5" />
      {formatDuration(remainingSec)} left
    </span>
  );
}
