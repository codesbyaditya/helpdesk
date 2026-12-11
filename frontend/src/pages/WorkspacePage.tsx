import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Inbox, Plus, RefreshCw, Search, X } from 'lucide-react';
import {
  ApiError,
  classifyRouteTicket,
  createTicket,
  fetchHealth,
  fetchQueues,
  fetchTicketDetail,
  fetchTickets,
} from '../api/client';
import {
  CategoryBadge,
  ConfidenceBadge,
  LanguageBadge,
  UrgencyBadge,
} from '../components/ClassificationBadges';
import { StaffHeader } from '../components/StaffHeader';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import type {
  QueueItem,
  TicketCategory,
  TicketDetail,
  TicketSummary,
  TicketUrgency,
} from '../types/ticket';

function formatCreatedTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat('en-IN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

const CATEGORY_OPTIONS: { value: TicketCategory; label: string }[] = [
  { value: 'billing', label: 'Billing' },
  { value: 'technical', label: 'Technical' },
  { value: 'security_incident', label: 'Security Incident' },
  { value: 'account', label: 'Account' },
  { value: 'other', label: 'Other' },
];

const URGENCY_OPTIONS: { value: TicketUrgency; label: string }[] = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'critical', label: 'Critical' },
];

export function WorkspacePage() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  const [confidenceThreshold, setConfidenceThreshold] = useState<number>(0.75);
  const [queues, setQueues] = useState<QueueItem[]>([]);
  const [selectedQueueId, setSelectedQueueId] = useState<number | null>(null);
  const [tickets, setTickets] = useState<TicketSummary[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedTicket, setSelectedTicket] = useState<TicketDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [savingOverride, setSavingOverride] = useState(false);
  const [overrideNotice, setOverrideNotice] = useState<string | null>(null);

  // Manual ticket modal state
  const [manualModalOpen, setManualModalOpen] = useState(false);
  const [manualName, setManualName] = useState('');
  const [manualEmail, setManualEmail] = useState('');
  const [manualSubject, setManualSubject] = useState('');
  const [manualBody, setManualBody] = useState('');
  const [manualSaving, setManualSaving] = useState(false);
  const [manualError, setManualError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((h) => {
        if (active && typeof h.confidence_threshold === 'number') {
          setConfidenceThreshold(h.confidence_threshold);
        }
      })
      .catch(() => {
        // handled by StaffHeader
      });
    return () => {
      active = false;
    };
  }, []);

  const handleAuthFailure = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        logout();
        navigate('/login', { replace: true });
        return true;
      }
      return false;
    },
    [logout, navigate]
  );

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [queueData, ticketData] = await Promise.all([
        fetchQueues(),
        fetchTickets({ queueId: selectedQueueId, search: searchQuery }),
      ]);
      setQueues(queueData);
      setTickets(ticketData);
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to load workspace data.');
    } finally {
      setLoading(false);
    }
  }, [selectedQueueId, searchQuery, handleAuthFailure]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadWorkspace();
    }, searchQuery ? 180 : 0);
    return () => clearTimeout(timer);
  }, [loadWorkspace, searchQuery]);

  const totalTicketCount = useMemo(
    () => queues.reduce((sum, q) => sum + q.ticket_count, 0),
    [queues]
  );

  const activeQueue = useMemo(
    () => queues.find((q) => q.id === selectedQueueId) ?? null,
    [queues, selectedQueueId]
  );

  async function handleSelectTicket(ticketNumber: string) {
    setLoadingDetail(true);
    setOverrideNotice(null);
    try {
      const detail = await fetchTicketDetail(ticketNumber);
      setSelectedTicket(detail);
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to load ticket details.');
    } finally {
      setLoadingDetail(false);
    }
  }

  async function handleOverrideChange(
    field: 'category' | 'urgency' | 'queue_id',
    value: string
  ) {
    if (!selectedTicket) return;
    setSavingOverride(true);
    setOverrideNotice(null);
    setError(null);

    const payload =
      field === 'queue_id'
        ? { queue_id: Number(value) }
        : field === 'category'
          ? { category: value as TicketCategory }
          : { urgency: value as TicketUrgency };

    try {
      const updated = await classifyRouteTicket(selectedTicket.ticket_number, payload);
      setSelectedTicket(updated);
      setOverrideNotice('Saved');
      setTimeout(() => setOverrideNotice(null), 2000);
      await loadWorkspace();
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to update ticket classification.');
    } finally {
      setSavingOverride(false);
    }
  }

  async function handleManualTicketSubmit(e: FormEvent) {
    e.preventDefault();
    setManualError(null);
    setManualSaving(true);
    try {
      const created = await createTicket({
        customer_name: manualName.trim(),
        customer_email: manualEmail.trim(),
        subject: manualSubject.trim(),
        body: manualBody.trim(),
      });
      setManualName('');
      setManualEmail('');
      setManualSubject('');
      setManualBody('');
      setManualModalOpen(false);
      setSelectedTicket(created);
      await loadWorkspace();
    } catch (err) {
      setManualError(err instanceof Error ? err.message : 'Unable to create manual ticket.');
    } finally {
      setManualSaving(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-white text-slate-900">
      <StaffHeader />

      <div className="flex flex-1 min-h-0 bg-white">
        {/* Left Queue Sidebar */}
        <aside
          aria-label="Ticket queues"
          className="w-60 shrink-0 border-r border-slate-200 bg-[#F8FAFC] flex flex-col"
        >
          <div className="px-4 py-3 border-b border-slate-200">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Queues
            </div>
          </div>

          <nav className="flex-1 overflow-y-auto p-2 space-y-0.5">
            <button
              type="button"
              onClick={() => setSelectedQueueId(null)}
              className={`w-full flex items-center justify-between rounded px-2.5 py-1.5 text-left text-xs font-medium transition-colors ${
                selectedQueueId === null
                  ? 'bg-slate-900 text-white'
                  : 'text-slate-700 hover:bg-slate-200/60 hover:text-slate-900'
              }`}
            >
              <span className="truncate">All Tickets</span>
              <span
                className={`ml-2 font-mono text-[11px] tabular-nums ${
                  selectedQueueId === null ? 'text-slate-300' : 'text-slate-500'
                }`}
              >
                {totalTicketCount}
              </span>
            </button>

            <div className="my-2 border-t border-slate-200" />

            {queues.map((queue) => {
              const isActive = selectedQueueId === queue.id;
              return (
                <button
                  key={queue.id}
                  type="button"
                  onClick={() => setSelectedQueueId(queue.id)}
                  title={queue.description}
                  className={`w-full flex items-center justify-between rounded px-2.5 py-1.5 text-left text-xs font-medium transition-colors ${
                    isActive
                      ? 'bg-slate-900 text-white'
                      : 'text-slate-700 hover:bg-slate-200/60 hover:text-slate-900'
                  }`}
                >
                  <span className="truncate">{queue.name}</span>
                  <span
                    className={`ml-2 font-mono text-[11px] tabular-nums ${
                      isActive ? 'text-slate-300' : 'text-slate-500'
                    }`}
                  >
                    {queue.ticket_count}
                  </span>
                </button>
              );
            })}
          </nav>

          <div className="border-t border-slate-200 px-4 py-3 text-[11px] text-slate-500">
            Low-confidence (&lt;{Math.round(confidenceThreshold * 100)}%) &rarr;{' '}
            <span className="font-medium text-slate-700">Triage</span>
          </div>
        </aside>

        {/* Main Ticket Table Pane */}
        <main className="flex-1 min-w-0 flex flex-col bg-white">
          <div className="border-b border-slate-200 px-5 py-3 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-semibold text-slate-900">
                  {activeQueue ? activeQueue.name : 'All Tickets'}
                </h1>
                <span className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[11px] text-slate-600 tabular-nums">
                  {tickets.length}
                </span>
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                {activeQueue
                  ? activeQueue.description
                  : 'All incoming customer support tickets across Cehpoint queues'}
              </p>
            </div>

            <div className="flex items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search ID, subject, customer..."
                  className="w-56 rounded border border-slate-300 bg-white pl-8 pr-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                />
              </div>

              <button
                type="button"
                onClick={() => void loadWorkspace()}
                className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </button>

              <button
                type="button"
                onClick={() => {
                  setManualError(null);
                  setManualModalOpen(true);
                }}
                className="inline-flex items-center gap-1 rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                <Plus className="h-3.5 w-3.5" />
                New Manual Ticket
              </button>
            </div>
          </div>

          {error && (
            <div
              role="alert"
              className="mx-5 mt-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800"
            >
              {error}
            </div>
          )}

          <div className="flex-1 overflow-auto">
            {loading && tickets.length === 0 ? (
              <div className="px-5 py-12 text-center text-xs text-slate-500">
                Loading tickets...
              </div>
            ) : tickets.length === 0 ? (
              <div className="px-5 py-16 text-center">
                <Inbox className="mx-auto h-7 w-7 text-slate-300" />
                <h2 className="mt-2.5 text-sm font-medium text-slate-900">
                  No tickets in {activeQueue ? activeQueue.name : 'this view'}
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Incoming customer tickets and manual tickets logged by staff will appear here.
                </p>
              </div>
            ) : (
              <table className="w-full border-collapse text-left">
                <thead className="sticky top-0 z-10 border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-5 py-2.5 w-28">Ticket #</th>
                    <th className="px-4 py-2.5">Subject &amp; Classification</th>
                    <th className="px-4 py-2.5 w-48">Customer</th>
                    <th className="px-4 py-2.5 w-28">Status</th>
                    <th className="px-5 py-2.5 w-36 text-right">Created Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 text-sm">
                  {tickets.map((ticket) => {
                    const isSelected = selectedTicket?.ticket_number === ticket.ticket_number;
                    const isLowConfidence =
                      ticket.confidence_score !== null &&
                      ticket.confidence_score < confidenceThreshold;
                    return (
                      <tr
                        key={ticket.id}
                        onClick={() => void handleSelectTicket(ticket.ticket_number)}
                        className={`cursor-pointer transition-colors ${
                          isSelected
                            ? 'bg-slate-100/80'
                            : isLowConfidence && ticket.queue_name === 'Triage'
                              ? 'bg-amber-50/40 hover:bg-amber-50/70'
                              : 'hover:bg-slate-50'
                        }`}
                      >
                        <td className="px-5 py-3 align-top">
                          <span className="font-mono text-xs font-medium text-slate-900">
                            {ticket.ticket_number}
                          </span>
                        </td>
                        <td className="px-4 py-3 align-top">
                          <div className="flex items-center gap-2">
                            <span className="text-xs font-medium text-slate-900 line-clamp-1">
                              {ticket.subject}
                            </span>
                            {selectedQueueId === null && ticket.queue_name && (
                              <span
                                className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-medium ${
                                  ticket.queue_name === 'Triage'
                                    ? 'border-amber-200 bg-amber-50 text-amber-800'
                                    : 'border-slate-200 bg-slate-50 text-slate-600'
                                }`}
                              >
                                {ticket.queue_name}
                              </span>
                            )}
                          </div>

                          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                            <LanguageBadge
                              language={ticket.detected_language}
                              script={ticket.detected_script}
                            />
                            <CategoryBadge category={ticket.category} />
                            <UrgencyBadge urgency={ticket.urgency} />
                            <ConfidenceBadge
                              score={ticket.confidence_score}
                              threshold={confidenceThreshold}
                            />
                          </div>

                          {ticket.latest_message_preview && (
                            <div className="mt-1 text-xs text-slate-500 line-clamp-1">
                              {ticket.latest_message_preview}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3 align-top">
                          <div className="text-xs font-medium text-slate-900 truncate">
                            {ticket.customer_name}
                          </div>
                          <div className="text-[11px] text-slate-500 truncate">
                            {ticket.customer_email}
                          </div>
                        </td>
                        <td className="px-4 py-3 align-top">
                          <StatusBadge status={ticket.status} />
                        </td>
                        <td
                          className="px-5 py-3 align-top text-right font-mono text-xs text-slate-500 tabular-nums whitespace-nowrap"
                          title={ticket.created_at}
                        >
                          {formatCreatedTime(ticket.created_at)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </main>

        {/* Right Ticket Inspection & Override Drawer */}
        {(selectedTicket || loadingDetail) && (
          <aside
            aria-label="Ticket details"
            className="w-[420px] shrink-0 border-l border-slate-200 bg-white flex flex-col"
          >
            {loadingDetail && !selectedTicket ? (
              <div className="p-5 text-xs text-slate-500">Loading ticket...</div>
            ) : (
              selectedTicket && (
                <>
                  <div className="border-b border-slate-200 px-4 py-3 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-900">
                        {selectedTicket.ticket_number}
                      </span>
                      <StatusBadge status={selectedTicket.status} />
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedTicket(null)}
                      aria-label="Close ticket detail"
                      className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="flex-1 overflow-y-auto p-4 space-y-4">
                    <div>
                      <h2 className="text-sm font-semibold text-slate-900">
                        {selectedTicket.subject}
                      </h2>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <LanguageBadge
                          language={selectedTicket.detected_language}
                          script={selectedTicket.detected_script}
                        />
                        <ConfidenceBadge
                          score={selectedTicket.confidence_score}
                          threshold={confidenceThreshold}
                        />
                      </div>

                      <div className="mt-2.5 grid grid-cols-2 gap-2 rounded border border-slate-200 bg-[#F8FAFC] p-3 text-xs">
                        <div>
                          <div className="text-[11px] text-slate-500">Customer</div>
                          <div className="font-medium text-slate-900 truncate">
                            {selectedTicket.customer_name}
                          </div>
                          <div className="text-[11px] text-slate-500 truncate">
                            {selectedTicket.customer_email}
                          </div>
                        </div>
                        <div>
                          <div className="text-[11px] text-slate-500">SLA Due</div>
                          <div className="font-mono text-[11px] font-medium text-slate-900 tabular-nums">
                            {selectedTicket.sla_due_at
                              ? formatCreatedTime(selectedTicket.sla_due_at)
                              : 'Not set'}
                          </div>
                          <div className="text-[11px] text-slate-500">
                            Created {formatCreatedTime(selectedTicket.created_at)}
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* Inline Override Controls (Category / Urgency / Queue) */}
                    <section
                      aria-label="Classification and routing override"
                      className="rounded border border-slate-200 bg-[#F8FAFC] p-3 space-y-2.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                          Classification &amp; Routing
                        </span>
                        {savingOverride ? (
                          <span className="text-[11px] text-slate-500">Saving...</span>
                        ) : (
                          overrideNotice && (
                            <span className="text-[11px] font-medium text-emerald-700">
                              {overrideNotice}
                            </span>
                          )
                        )}
                      </div>

                      <div className="grid grid-cols-3 gap-2 text-xs">
                        <div>
                          <label
                            htmlFor="override_category"
                            className="block text-[11px] text-slate-500"
                          >
                            Category
                          </label>
                          <select
                            id="override_category"
                            disabled={savingOverride}
                            value={selectedTicket.category ?? 'other'}
                            onChange={(e) =>
                              void handleOverrideChange('category', e.target.value)
                            }
                            className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                          >
                            {CATEGORY_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </div>

                        <div>
                          <label
                            htmlFor="override_urgency"
                            className="block text-[11px] text-slate-500"
                          >
                            Urgency
                          </label>
                          <select
                            id="override_urgency"
                            disabled={savingOverride}
                            value={selectedTicket.urgency ?? 'medium'}
                            onChange={(e) =>
                              void handleOverrideChange('urgency', e.target.value)
                            }
                            className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                          >
                            {URGENCY_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </div>

                        <div>
                          <label
                            htmlFor="override_queue"
                            className="block text-[11px] text-slate-500"
                          >
                            Queue
                          </label>
                          <select
                            id="override_queue"
                            disabled={savingOverride}
                            value={selectedTicket.queue_id}
                            onChange={(e) =>
                              void handleOverrideChange('queue_id', e.target.value)
                            }
                            className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                          >
                            {queues.map((q) => (
                              <option key={q.id} value={q.id}>
                                {q.name}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>
                    </section>

                    <div>
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Messages &amp; Audit Trail ({selectedTicket.messages.length})
                      </div>
                      <div className="mt-2 space-y-2">
                        {selectedTicket.messages.map((msg) => {
                          const isSystem = msg.sender_type === 'system';
                          return (
                            <div
                              key={msg.id}
                              className={`rounded border p-3 text-xs ${
                                isSystem
                                  ? 'border-slate-200 bg-[#F8FAFC]'
                                  : 'border-slate-200 bg-white'
                              }`}
                            >
                              <div className="flex items-center justify-between text-[11px] text-slate-500">
                                <div className="flex items-center gap-1.5">
                                  <span className="font-medium uppercase tracking-wide text-slate-700">
                                    {msg.sender_type}
                                  </span>
                                  {msg.is_internal_note && (
                                    <span className="rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-500">
                                      Internal
                                    </span>
                                  )}
                                </div>
                                <span className="font-mono tabular-nums">
                                  {formatCreatedTime(msg.created_at)}
                                </span>
                              </div>
                              <p
                                className={`mt-1.5 whitespace-pre-wrap leading-relaxed ${
                                  isSystem ? 'text-slate-600' : 'text-slate-800'
                                }`}
                              >
                                {msg.body}
                              </p>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  </div>
                </>
              )
            )}
          </aside>
        )}
      </div>

      {/* New Manual Ticket Modal */}
      {manualModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="manual-ticket-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 px-4"
        >
          <div className="w-full max-w-lg rounded-md border border-slate-200 bg-white">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
              <h2 id="manual-ticket-title" className="text-sm font-semibold text-slate-900">
                Log Manual Ticket (Phone / Walk-in)
              </h2>
              <button
                type="button"
                onClick={() => setManualModalOpen(false)}
                aria-label="Close modal"
                className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleManualTicketSubmit} className="p-5 space-y-4">
              {manualError && (
                <div
                  role="alert"
                  className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800"
                >
                  {manualError}
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="manual_name"
                    className="block text-xs font-medium text-slate-700"
                  >
                    Customer Name
                  </label>
                  <input
                    id="manual_name"
                    type="text"
                    required
                    value={manualName}
                    onChange={(e) => setManualName(e.target.value)}
                    placeholder="Sayan Mukherjee"
                    className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                  />
                </div>
                <div>
                  <label
                    htmlFor="manual_email"
                    className="block text-xs font-medium text-slate-700"
                  >
                    Customer Email
                  </label>
                  <input
                    id="manual_email"
                    type="email"
                    required
                    value={manualEmail}
                    onChange={(e) => setManualEmail(e.target.value)}
                    placeholder="sayan@client.in"
                    className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="manual_subject"
                  className="block text-xs font-medium text-slate-700"
                >
                  Subject
                </label>
                <input
                  id="manual_subject"
                  type="text"
                  required
                  value={manualSubject}
                  onChange={(e) => setManualSubject(e.target.value)}
                  placeholder="Summary of customer inquiry"
                  className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                />
              </div>

              <div>
                <label htmlFor="manual_body" className="block text-xs font-medium text-slate-700">
                  Details
                </label>
                <textarea
                  id="manual_body"
                  required
                  rows={4}
                  value={manualBody}
                  onChange={(e) => setManualBody(e.target.value)}
                  placeholder="Enter details captured from phone call or walk-in..."
                  className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                />
              </div>

              <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={() => setManualModalOpen(false)}
                  className="rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={manualSaving}
                  className="rounded bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
                >
                  {manualSaving ? 'Creating...' : 'Create Ticket'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
