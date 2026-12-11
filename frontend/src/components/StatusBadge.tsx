import type { TicketStatus } from '../types/ticket';

const STATUS_STYLES: Record<TicketStatus, { label: string; classes: string; dot: string }> = {
  open: {
    label: 'Open',
    classes: 'bg-sky-50 text-sky-800 border-sky-200',
    dot: 'bg-sky-600',
  },
  in_progress: {
    label: 'In Progress',
    classes: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-600',
  },
  waiting: {
    label: 'Waiting',
    classes: 'bg-slate-100 text-slate-700 border-slate-300',
    dot: 'bg-slate-500',
  },
  resolved: {
    label: 'Resolved',
    classes: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    dot: 'bg-emerald-600',
  },
};

export function StatusBadge({ status }: { status: TicketStatus }) {
  const cfg = STATUS_STYLES[status] ?? STATUS_STYLES.open;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs font-medium ${cfg.classes}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
      {cfg.label}
    </span>
  );
}
