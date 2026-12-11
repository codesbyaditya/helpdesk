import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Inbox,
  Lock,
  MessageSquare,
  Plus,
  RefreshCw,
  Search,
  Send,
  SlidersHorizontal,
  Sparkles,
  X,
} from 'lucide-react';
import {
  ApiError,
  classifyRouteTicket,
  createTicket,
  draftTicketReply,
  fetchHealth,
  fetchQueues,
  fetchTicketDetail,
  fetchTickets,
  postTicketMessage,
  updateTicketStatus,
} from '../api/client';
import {
  CategoryBadge,
  ConfidenceBadge,
  LanguageBadge,
  UrgencyBadge,
} from '../components/ClassificationBadges';
import { SlaCountdownBadge } from '../components/SlaCountdownBadge';
import { StaffHeader } from '../components/StaffHeader';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import type {
  QueueItem,
  TicketCategory,
  TicketDetail,
  TicketStatus,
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

const LANGUAGE_DISPLAY: Record<string, string> = {
  en: 'English',
  hi: 'Hindi',
  bn: 'Bangla',
  hinglish: 'Hinglish',
  banglish: 'Banglish',
};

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

const STATUS_OPTIONS: { value: TicketStatus; label: string }[] = [
  { value: 'open', label: 'Open' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'waiting', label: 'Waiting' },
  { value: 'resolved', label: 'Resolved' },
];

export function WorkspacePage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [nowMs, setNowMs] = useState<number>(() => Date.now());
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
  const [savingStatus, setSavingStatus] = useState(false);
  const [actionNotice, setActionNotice] = useState<string | null>(null);

  // Composer state
  const [composerTab, setComposerTab] = useState<'reply' | 'note'>('reply');
  const [replyText, setReplyText] = useState('');
  const [noteText, setNoteText] = useState('');
  const [drafting, setDrafting] = useState(false);
  const [draftSource, setDraftSource] = useState<'llm' | 'fallback' | null>(null);
  const [sendingMsg, setSendingMsg] = useState(false);

  // Manual ticket modal state
  const [manualModalOpen, setManualModalOpen] = useState(false);
  const [manualName, setManualName] = useState('');
  const [manualEmail, setManualEmail] = useState('');
  const [manualSubject, setManualSubject] = useState('');
  const [manualBody, setManualBody] = useState('');
  const [manualSaving, setManualSaving] = useState(false);
  const [manualError, setManualError] = useState<string | null>(null);

  // Tick SLA countdown badges every 30 seconds
  useEffect(() => {
    const interval = setInterval(() => {
      setNowMs(Date.now());
    }, 30000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((h) => {
        if (active && typeof h.confidence_threshold === 'number') {
          setConfidenceThreshold(h.confidence_threshold);
        }
      })
      .catch(() => {
        // ignore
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

  const loadTicketDetail = useCallback(
    async (ticketNumber: string) => {
      setLoadingDetail(true);
      try {
        const detail = await fetchTicketDetail(ticketNumber);
        setSelectedTicket(detail);
      } catch (err) {
        if (handleAuthFailure(err)) return;
        setError(err instanceof Error ? err.message : 'Failed to load ticket details.');
      } finally {
        setLoadingDetail(false);
      }
    },
    [handleAuthFailure]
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
      setNowMs(Date.now());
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

  // Auto-select first ticket when list loads and nothing is selected
  useEffect(() => {
    if (!selectedTicket && tickets.length > 0 && !loadingDetail) {
      void loadTicketDetail(tickets[0].ticket_number);
    }
  }, [tickets, selectedTicket, loadingDetail, loadTicketDetail]);

  const totalTicketCount = useMemo(
    () => queues.reduce((sum, q) => sum + q.ticket_count, 0),
    [queues]
  );

  const activeQueue = useMemo(
    () => queues.find((q) => q.id === selectedQueueId) ?? null,
    [queues, selectedQueueId]
  );

  function showTransientNotice(msg: string) {
    setActionNotice(msg);
    setTimeout(() => setActionNotice(null), 2200);
  }

  async function handleSelectTicket(ticketNumber: string) {
    setActionNotice(null);
    setDraftSource(null);
    setReplyText('');
    setNoteText('');
    await loadTicketDetail(ticketNumber);
  }

  async function handleOverrideChange(
    field: 'category' | 'urgency' | 'queue_id',
    value: string
  ) {
    if (!selectedTicket) return;
    setSavingOverride(true);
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
      showTransientNotice('Override saved');
      await loadWorkspace();
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to update ticket classification.');
    } finally {
      setSavingOverride(false);
    }
  }

  async function handleStatusChange(newStatus: TicketStatus) {
    if (!selectedTicket) return;
    setSavingStatus(true);
    setError(null);
    try {
      const updated = await updateTicketStatus(selectedTicket.ticket_number, newStatus);
      setSelectedTicket(updated);
      showTransientNotice(`Status: ${newStatus.replace('_', ' ')}`);
      await loadWorkspace();
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to update status.');
    } finally {
      setSavingStatus(false);
    }
  }

  async function handleGenerateDraft() {
    if (!selectedTicket) return;
    setDrafting(true);
    setError(null);
    try {
      const res = await draftTicketReply(selectedTicket.ticket_number);
      setReplyText(res.draft);
      setDraftSource(res.source);
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to generate AI draft.');
    } finally {
      setDrafting(false);
    }
  }

  async function handleSendComposer(e: FormEvent) {
    e.preventDefault();
    if (!selectedTicket) return;

    const isNote = composerTab === 'note';
    const content = (isNote ? noteText : replyText).trim();
    if (!content) return;

    setSendingMsg(true);
    setError(null);
    try {
      const updated = await postTicketMessage(selectedTicket.ticket_number, content, isNote);
      setSelectedTicket(updated);
      if (isNote) {
        setNoteText('');
        showTransientNotice('Private note added');
      } else {
        setReplyText('');
        setDraftSource(null);
        showTransientNotice('Reply sent');
      }
      await loadWorkspace();
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to send message.');
    } finally {
      setSendingMsg(false);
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

  const detectedLangLabel =
    LANGUAGE_DISPLAY[(selectedTicket?.detected_language ?? 'en').toLowerCase()] ??
    'English';

  return (
    <div className="h-screen flex flex-col bg-white text-slate-900 overflow-hidden">
      <StaffHeader />

      {/* Three-Pane Support Console */}
      <div className="flex flex-1 min-h-0 bg-white">
        {/* Pane 1: Left Queue & Navigation Sidebar */}
        <aside
          aria-label="Ticket queues"
          className="w-52 shrink-0 border-r border-slate-200 bg-[#F8FAFC] flex flex-col"
        >
          <div className="px-3.5 py-2.5 border-b border-slate-200">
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

            <div className="my-1.5 border-t border-slate-200" />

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

          <div className="border-t border-slate-200 p-2 space-y-0.5">
            <Link
              to="/reports"
              className="flex items-center gap-2 rounded px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200/60 hover:text-slate-900"
            >
              <BarChart3 className="h-3.5 w-3.5 text-slate-500" />
              Reports
            </Link>
            {user?.role === 'admin' && (
              <Link
                to="/admin/rules"
                className="flex items-center gap-2 rounded px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200/60 hover:text-slate-900"
              >
                <SlidersHorizontal className="h-3.5 w-3.5 text-slate-500" />
                Routing Rules
              </Link>
            )}
          </div>
        </aside>

        {/* Pane 2: Middle Ticket List */}
        <section
          aria-label="Queue ticket list"
          className="w-[400px] xl:w-[440px] shrink-0 border-r border-slate-200 flex flex-col bg-white min-h-0"
        >
          <div className="border-b border-slate-200 px-3.5 py-2.5 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <h1 className="text-sm font-semibold text-slate-900 truncate">
                  {activeQueue ? activeQueue.name : 'All Tickets'}
                </h1>
                <span className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[11px] text-slate-600 tabular-nums">
                  {tickets.length}
                </span>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => void loadWorkspace()}
                  title="Refresh queue"
                  className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setManualError(null);
                    setManualModalOpen(true);
                  }}
                  className="inline-flex items-center gap-1 rounded bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                >
                  <Plus className="h-3.5 w-3.5" />
                  New
                </button>
              </div>
            </div>

            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search ID, subject, customer..."
                className="w-full rounded border border-slate-300 bg-white pl-8 pr-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
              />
            </div>
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-slate-200">
            {loading && tickets.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-500">Loading tickets...</div>
            ) : tickets.length === 0 ? (
              <div className="p-10 text-center">
                <Inbox className="mx-auto h-6 w-6 text-slate-300" />
                <div className="mt-2 text-xs font-medium text-slate-900">
                  No tickets in {activeQueue ? activeQueue.name : 'this view'}
                </div>
                <p className="mt-1 text-[11px] text-slate-500">
                  Incoming customer tickets and manual logs appear here.
                </p>
              </div>
            ) : (
              tickets.map((ticket) => {
                const isSelected = selectedTicket?.ticket_number === ticket.ticket_number;
                const isLowConfidence =
                  ticket.confidence_score !== null &&
                  ticket.confidence_score < confidenceThreshold;

                return (
                  <button
                    key={ticket.id}
                    type="button"
                    onClick={() => void handleSelectTicket(ticket.ticket_number)}
                    className={`w-full text-left px-3.5 py-3 transition-colors block ${
                      isSelected
                        ? 'bg-slate-100/90 border-l-2 border-l-slate-900'
                        : isLowConfidence && ticket.queue_name === 'Triage'
                          ? 'bg-amber-50/40 hover:bg-amber-50/70'
                          : 'hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5 min-w-0">
                        <span className="font-mono text-xs font-semibold text-slate-900">
                          {ticket.ticket_number}
                        </span>
                        {selectedQueueId === null && ticket.queue_name && (
                          <span
                            className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${
                              ticket.queue_name === 'Triage'
                                ? 'border-amber-200 bg-amber-50 text-amber-800'
                                : 'border-slate-200 bg-slate-50 text-slate-600'
                            }`}
                          >
                            {ticket.queue_name}
                          </span>
                        )}
                      </div>

                      <SlaCountdownBadge
                        slaDueAt={ticket.sla_due_at}
                        status={ticket.status}
                        resolvedAt={ticket.resolved_at}
                        nowMs={nowMs}
                      />
                    </div>

                    <div className="mt-1 text-xs font-medium text-slate-900 line-clamp-1">
                      {ticket.subject}
                    </div>

                    <div className="mt-1.5 flex flex-wrap items-center gap-1">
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

                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                      <span className="truncate pr-2">{ticket.customer_name}</span>
                      <div className="flex items-center gap-2 shrink-0">
                        <StatusBadge status={ticket.status} />
                      </div>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </section>

        {/* Pane 3: Right Active Ticket Detail, Thread & Composer */}
        <main className="flex-1 min-w-0 flex flex-col bg-white min-h-0">
          {error && (
            <div
              role="alert"
              className="mx-5 mt-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800 flex items-center justify-between"
            >
              <span>{error}</span>
              <button
                type="button"
                onClick={() => setError(null)}
                className="text-rose-700 hover:text-rose-900"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {loadingDetail && !selectedTicket ? (
            <div className="flex-1 flex items-center justify-center text-xs text-slate-500">
              Loading conversation...
            </div>
          ) : !selectedTicket ? (
            <div className="flex-1 flex flex-col items-center justify-center px-6 text-center">
              <MessageSquare className="h-8 w-8 text-slate-300" />
              <div className="mt-2 text-sm font-medium text-slate-900">Select a ticket</div>
              <p className="mt-1 text-xs text-slate-500">
                Choose a ticket from the middle list to inspect the thread, draft a multilingual
                reply, or add an internal note.
              </p>
            </div>
          ) : (
            <>
              {/* Active Ticket Header + Controls */}
              <div className="border-b border-slate-200 px-5 py-3.5 space-y-3 bg-white shrink-0">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-900">
                        {selectedTicket.ticket_number}
                      </span>
                      <SlaCountdownBadge
                        slaDueAt={selectedTicket.sla_due_at}
                        status={selectedTicket.status}
                        resolvedAt={selectedTicket.resolved_at}
                        nowMs={nowMs}
                      />
                      <LanguageBadge
                        language={selectedTicket.detected_language}
                        script={selectedTicket.detected_script}
                      />
                      <ConfidenceBadge
                        score={selectedTicket.confidence_score}
                        threshold={confidenceThreshold}
                      />
                      {actionNotice && (
                        <span className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                          {actionNotice}
                        </span>
                      )}
                    </div>

                    <h2 className="mt-1 text-base font-semibold text-slate-900 leading-snug">
                      {selectedTicket.subject}
                    </h2>
                    <div className="mt-0.5 text-xs text-slate-500">
                      <span className="font-medium text-slate-800">
                        {selectedTicket.customer_name}
                      </span>{' '}
                      &lt;{selectedTicket.customer_email}&gt; &middot; Created{' '}
                      {formatCreatedTime(selectedTicket.created_at)}
                    </div>
                  </div>

                  {/* Status Selector */}
                  <div className="shrink-0">
                    <label
                      htmlFor="ticket_status_select"
                      className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500"
                    >
                      Status
                    </label>
                    <select
                      id="ticket_status_select"
                      disabled={savingStatus}
                      value={selectedTicket.status}
                      onChange={(e) => void handleStatusChange(e.target.value as TicketStatus)}
                      className="mt-1 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                    >
                      {STATUS_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Inline Classification & Queue Override Bar */}
                <div className="grid grid-cols-3 gap-2.5 rounded border border-slate-200 bg-[#F8FAFC] p-2.5 text-xs">
                  <div>
                    <label
                      htmlFor="override_category"
                      className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500"
                    >
                      Category
                    </label>
                    <select
                      id="override_category"
                      disabled={savingOverride}
                      value={selectedTicket.category ?? 'other'}
                      onChange={(e) => void handleOverrideChange('category', e.target.value)}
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
                      className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500"
                    >
                      Urgency
                    </label>
                    <select
                      id="override_urgency"
                      disabled={savingOverride}
                      value={selectedTicket.urgency ?? 'medium'}
                      onChange={(e) => void handleOverrideChange('urgency', e.target.value)}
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
                      className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500"
                    >
                      Queue
                    </label>
                    <select
                      id="override_queue"
                      disabled={savingOverride}
                      value={selectedTicket.queue_id}
                      onChange={(e) => void handleOverrideChange('queue_id', e.target.value)}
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
              </div>

              {/* Chronological Conversation Thread */}
              <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3 bg-[#F8FAFC]/50">
                {selectedTicket.messages.map((msg) => {
                  const isSystem = msg.sender_type === 'system';
                  const isPrivateNote = !isSystem && msg.is_internal_note;
                  const isAgentReply = msg.sender_type === 'agent' && !msg.is_internal_note;

                  if (isSystem) {
                    return (
                      <div
                        key={msg.id}
                        className="rounded border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600 flex items-center justify-between gap-3"
                      >
                        <span className="truncate">{msg.body}</span>
                        <span className="font-mono text-[10px] text-slate-400 shrink-0 tabular-nums">
                          {formatCreatedTime(msg.created_at)}
                        </span>
                      </div>
                    );
                  }

                  return (
                    <article
                      key={msg.id}
                      className={`rounded-md border p-3.5 text-xs ${
                        isPrivateNote
                          ? 'border-amber-200 bg-[#FFFBEB]'
                          : isAgentReply
                            ? 'border-sky-200 bg-sky-50/40'
                            : 'border-slate-200 bg-white'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-slate-900">
                            {isPrivateNote
                              ? 'Internal Note'
                              : isAgentReply
                                ? 'Cehpoint Agent Reply'
                                : selectedTicket.customer_name}
                          </span>
                          {isPrivateNote && (
                            <span className="inline-flex items-center gap-1 rounded border border-amber-300 bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-900">
                              <Lock className="h-2.5 w-2.5" />
                              PRIVATE NOTE
                            </span>
                          )}
                          {isAgentReply && (
                            <span className="rounded border border-sky-200 bg-white px-1.5 py-0.5 text-[10px] font-medium text-sky-800">
                              Public
                            </span>
                          )}
                        </div>
                        <span className="font-mono text-[11px] text-slate-500 tabular-nums">
                          {formatCreatedTime(msg.created_at)}
                        </span>
                      </div>
                      <p className="mt-2 whitespace-pre-wrap text-slate-800 leading-relaxed text-[13px]">
                        {msg.body}
                      </p>
                    </article>
                  );
                })}
              </div>

              {/* Bottom Composer Box (Public Reply vs Internal Note) */}
              <form
                onSubmit={handleSendComposer}
                className="border-t border-slate-200 bg-white px-5 py-3.5 shrink-0"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
                  <div className="inline-flex rounded border border-slate-200 bg-slate-50 p-0.5">
                    <button
                      type="button"
                      onClick={() => setComposerTab('reply')}
                      className={`rounded px-3 py-1 text-xs font-medium transition-colors ${
                        composerTab === 'reply'
                          ? 'bg-white text-slate-900 shadow-sm'
                          : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      Public Reply
                    </button>
                    <button
                      type="button"
                      onClick={() => setComposerTab('note')}
                      className={`inline-flex items-center gap-1 rounded px-3 py-1 text-xs font-medium transition-colors ${
                        composerTab === 'note'
                          ? 'bg-[#FFFBEB] text-amber-900 border border-amber-200'
                          : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      <Lock className="h-3 w-3" />
                      Internal Note
                    </button>
                  </div>

                  {composerTab === 'reply' ? (
                    <div className="flex items-center gap-2">
                      {draftSource && (
                        <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600">
                          {draftSource === 'llm'
                            ? 'Gemini AI Draft (review before sending)'
                            : 'Offline Multilingual Draft (review before sending)'}
                        </span>
                      )}
                      <button
                        type="button"
                        disabled={drafting}
                        onClick={() => void handleGenerateDraft()}
                        className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-60"
                      >
                        <Sparkles className="h-3.5 w-3.5 text-slate-600" />
                        {drafting
                          ? 'Drafting...'
                          : `Generate AI Draft (in ${detectedLangLabel})`}
                      </button>
                    </div>
                  ) : (
                    <span className="text-[11px] font-medium text-amber-800">
                      Private to Cehpoint staff &mdash; hidden from customer tracking
                    </span>
                  )}
                </div>

                <textarea
                  rows={4}
                  value={composerTab === 'reply' ? replyText : noteText}
                  onChange={(e) =>
                    composerTab === 'reply'
                      ? setReplyText(e.target.value)
                      : setNoteText(e.target.value)
                  }
                  placeholder={
                    composerTab === 'reply'
                      ? `Write or generate a reply in ${detectedLangLabel}...`
                      : 'Add an internal note for teammates (not visible to the customer)...'
                  }
                  className={`w-full rounded border px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-1 ${
                    composerTab === 'note'
                      ? 'border-amber-300 bg-[#FFFBEB] focus:border-amber-500 focus:ring-amber-500'
                      : 'border-slate-300 bg-white focus:border-slate-900 focus:ring-slate-900'
                  }`}
                />

                <div className="mt-2.5 flex items-center justify-between">
                  <span className="text-[11px] text-slate-500">
                    {composerTab === 'reply'
                      ? 'Customer sees this reply on the Track Ticket portal.'
                      : 'Stored as is_internal_note=true.'}
                  </span>

                  <button
                    type="submit"
                    disabled={
                      sendingMsg ||
                      !(composerTab === 'reply' ? replyText.trim() : noteText.trim())
                    }
                    className={`inline-flex items-center gap-1.5 rounded px-3.5 py-1.5 text-xs font-medium text-white disabled:opacity-50 ${
                      composerTab === 'note'
                        ? 'bg-amber-700 hover:bg-amber-800'
                        : 'bg-slate-900 hover:bg-slate-800'
                    }`}
                  >
                    <Send className="h-3.5 w-3.5" />
                    {sendingMsg
                      ? 'Saving...'
                      : composerTab === 'note'
                        ? 'Add Private Note'
                        : 'Send Reply'}
                  </button>
                </div>
              </form>
            </>
          )}
        </main>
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
