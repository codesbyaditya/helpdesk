import { FormEvent, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, CheckCircle2, Copy, Search } from 'lucide-react';
import { createTicket, trackPublicTicket } from '../api/client';
import type { PublicTicketTrack, TicketDetail } from '../types/ticket';
import { StatusBadge } from '../components/StatusBadge';

type PortalTab = 'submit' | 'track';

function formatDateTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat('en-IN', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(d);
}

export function CustomerPortalPage() {
  const [activeTab, setActiveTab] = useState<PortalTab>('submit');

  // Submit form state
  const [customerName, setCustomerName] = useState('');
  const [customerEmail, setCustomerEmail] = useState('');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submittedTicket, setSubmittedTicket] = useState<TicketDetail | null>(null);
  const [copied, setCopied] = useState(false);

  // Track ticket state
  const [trackNumber, setTrackNumber] = useState('');
  const [trackEmail, setTrackEmail] = useState('');
  const [tracking, setTracking] = useState(false);
  const [trackError, setTrackError] = useState<string | null>(null);
  const [trackedTicket, setTrackedTicket] = useState<PublicTicketTrack | null>(null);

  async function handleSubmitTicket(e: FormEvent) {
    e.preventDefault();
    setSubmitError(null);
    setSubmitting(true);

    try {
      const created = await createTicket({
        customer_name: customerName.trim(),
        customer_email: customerEmail.trim(),
        subject: subject.trim(),
        body: body.trim(),
      });
      setSubmittedTicket(created);
      setCustomerName('');
      setCustomerEmail('');
      setSubject('');
      setBody('');
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Unable to submit ticket.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCopyNumber() {
    if (!submittedTicket) return;
    try {
      await navigator.clipboard.writeText(submittedTicket.ticket_number);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard unavailable
    }
  }

  async function runTrackLookup(numberVal: string, emailVal: string) {
    setTrackError(null);
    setTracking(true);
    try {
      const result = await trackPublicTicket(numberVal, emailVal);
      setTrackedTicket(result);
    } catch (err) {
      setTrackedTicket(null);
      setTrackError(
        err instanceof Error
          ? err.message
          : 'No matching ticket found for that ticket number and email.'
      );
    } finally {
      setTracking(false);
    }
  }

  async function handleTrackSubmit(e: FormEvent) {
    e.preventDefault();
    await runTrackLookup(trackNumber, trackEmail);
  }

  function handleTrackCreatedTicket() {
    if (!submittedTicket) return;
    setTrackNumber(submittedTicket.ticket_number);
    setTrackEmail(submittedTicket.customer_email);
    setActiveTab('track');
    void runTrackLookup(submittedTicket.ticket_number, submittedTicket.customer_email);
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-slate-900">
      {/* Public-only Header (no workspace links) */}
      <header className="h-12 shrink-0 border-b border-slate-200 bg-white px-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="h-6 w-6 rounded bg-slate-900 text-white flex items-center justify-center font-mono text-xs font-semibold">
            C
          </div>
          <span className="text-sm font-semibold tracking-tight text-slate-900">
            Cehpoint Support
          </span>
        </div>

        <nav className="flex items-center gap-1" aria-label="Customer portal navigation">
          <button
            type="button"
            onClick={() => setActiveTab('submit')}
            className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
              activeTab === 'submit'
                ? 'bg-slate-900 text-white'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`}
          >
            Submit Request
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('track')}
            className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
              activeTab === 'track'
                ? 'bg-slate-900 text-white'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`}
          >
            Track Your Ticket
          </button>
        </nav>
      </header>

      <main className="flex-1 px-4 py-10">
        <div className="mx-auto max-w-xl">
          {activeTab === 'submit' ? (
            <>
              <div className="mb-6">
                <h1 className="text-lg font-semibold tracking-tight text-slate-900">
                  Submit a Support Request
                </h1>
                <p className="mt-1 text-sm text-slate-600">
                  Describe your issue in English, Hindi, Bangla, Hinglish, or Banglish. A reference
                  number will be generated immediately.
                </p>
              </div>

              {submittedTicket ? (
                <section
                  aria-label="Ticket confirmation"
                  className="rounded-md border border-slate-200 bg-white p-6"
                >
                  <div className="flex items-start gap-3">
                    <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                    <div className="flex-1">
                      <h2 className="text-sm font-semibold text-slate-900">
                        Ticket created and queued
                      </h2>
                      <p className="mt-1 text-sm text-slate-600">
                        Your support request has been logged. Save your ticket reference number to
                        check progress anytime.
                      </p>
                    </div>
                  </div>

                  <div className="mt-5 rounded border border-slate-200 bg-slate-50 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                          Ticket Reference
                        </div>
                        <div className="mt-1 flex items-center gap-2">
                          <span
                            data-testid="ticket-number"
                            className="font-mono text-xl font-semibold tracking-tight text-slate-900"
                          >
                            {submittedTicket.ticket_number}
                          </span>
                          <button
                            type="button"
                            onClick={handleCopyNumber}
                            className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                          >
                            {copied ? (
                              <>
                                <Check className="h-3.5 w-3.5 text-emerald-600" />
                                Copied
                              </>
                            ) : (
                              <>
                                <Copy className="h-3.5 w-3.5 text-slate-500" />
                                Copy
                              </>
                            )}
                          </button>
                        </div>
                      </div>

                      <StatusBadge status={submittedTicket.status} />
                    </div>

                    <dl className="mt-4 grid grid-cols-1 gap-2 border-t border-slate-200 pt-3 text-xs sm:grid-cols-2">
                      <div>
                        <dt className="text-slate-500">Subject</dt>
                        <dd className="mt-0.5 font-medium text-slate-900">
                          {submittedTicket.subject}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-slate-500">Submitted By</dt>
                        <dd className="mt-0.5 font-medium text-slate-900">
                          {submittedTicket.customer_name} ({submittedTicket.customer_email})
                        </dd>
                      </div>
                    </dl>
                  </div>

                  <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
                    <button
                      type="button"
                      onClick={() => setSubmittedTicket(null)}
                      className="rounded border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      Submit Another Ticket
                    </button>

                    <button
                      type="button"
                      onClick={handleTrackCreatedTicket}
                      className="rounded bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      Track This Ticket
                    </button>
                  </div>
                </section>
              ) : (
                <form
                  onSubmit={handleSubmitTicket}
                  className="rounded-md border border-slate-200 bg-white p-6 space-y-4"
                >
                  {submitError && (
                    <div
                      role="alert"
                      className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800"
                    >
                      {submitError}
                    </div>
                  )}

                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="customer_name"
                        className="block text-xs font-medium text-slate-700"
                      >
                        Full Name
                      </label>
                      <input
                        id="customer_name"
                        name="customer_name"
                        type="text"
                        required
                        value={customerName}
                        onChange={(e) => setCustomerName(e.target.value)}
                        placeholder="Raghav Verma"
                        className="mt-1.5 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="customer_email"
                        className="block text-xs font-medium text-slate-700"
                      >
                        Email Address
                      </label>
                      <input
                        id="customer_email"
                        name="customer_email"
                        type="email"
                        required
                        value={customerEmail}
                        onChange={(e) => setCustomerEmail(e.target.value)}
                        placeholder="raghav@company.in"
                        className="mt-1.5 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                      />
                    </div>
                  </div>

                  <div>
                    <label htmlFor="subject" className="block text-xs font-medium text-slate-700">
                      Subject
                    </label>
                    <input
                      id="subject"
                      name="subject"
                      type="text"
                      required
                      value={subject}
                      onChange={(e) => setSubject(e.target.value)}
                      placeholder="Payment kat gaya par subscription active nahi hua"
                      className="mt-1.5 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                    />
                  </div>

                  <div>
                    <label htmlFor="body" className="block text-xs font-medium text-slate-700">
                      Message
                    </label>
                    <textarea
                      id="body"
                      name="body"
                      required
                      rows={5}
                      value={body}
                      onChange={(e) => setBody(e.target.value)}
                      placeholder="Describe what happened, including invoice numbers, error codes, or account details..."
                      className="mt-1.5 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                    />
                  </div>

                  <div className="flex items-center justify-between border-t border-slate-100 pt-4">
                    <span className="text-xs text-slate-500">
                      Multilingual intake: EN, HI, BN, Hinglish, Banglish
                    </span>

                    <button
                      type="submit"
                      disabled={submitting}
                      className="rounded bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {submitting ? 'Submitting...' : 'Submit Ticket'}
                    </button>
                  </div>
                </form>
              )}
            </>
          ) : (
            <>
              <div className="mb-6">
                <h1 className="text-lg font-semibold tracking-tight text-slate-900">
                  Track Your Ticket
                </h1>
                <p className="mt-1 text-sm text-slate-600">
                  Enter your ticket number and the email address used during submission to check
                  current status.
                </p>
              </div>

              <form
                onSubmit={handleTrackSubmit}
                className="rounded-md border border-slate-200 bg-white p-6 space-y-4"
              >
                {trackError && (
                  <div
                    role="alert"
                    className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800"
                  >
                    {trackError}
                  </div>
                )}

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="track_ticket_number"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Ticket Number
                    </label>
                    <input
                      id="track_ticket_number"
                      type="text"
                      required
                      value={trackNumber}
                      onChange={(e) => setTrackNumber(e.target.value)}
                      placeholder="CEH-1001"
                      className="mt-1.5 w-full rounded border border-slate-300 bg-white px-3 py-2 font-mono text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="track_email"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Email Address
                    </label>
                    <input
                      id="track_email"
                      type="email"
                      required
                      value={trackEmail}
                      onChange={(e) => setTrackEmail(e.target.value)}
                      placeholder="raghav@company.in"
                      className="mt-1.5 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                    />
                  </div>
                </div>

                <div className="flex justify-end border-t border-slate-100 pt-4">
                  <button
                    type="submit"
                    disabled={tracking}
                    className="inline-flex items-center gap-1.5 rounded bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    <Search className="h-3.5 w-3.5" />
                    {tracking ? 'Checking...' : 'Check Status'}
                  </button>
                </div>
              </form>

              {trackedTicket && (
                <section
                  aria-label="Ticket status details"
                  className="mt-4 rounded-md border border-slate-200 bg-white p-6 space-y-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
                    <div>
                      <div className="font-mono text-sm font-semibold text-slate-900">
                        {trackedTicket.ticket_number}
                      </div>
                      <h2 className="mt-0.5 text-sm font-medium text-slate-900">
                        {trackedTicket.subject}
                      </h2>
                    </div>
                    <StatusBadge status={trackedTicket.status} />
                  </div>

                  <dl className="grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <dt className="text-slate-500">Assigned Queue</dt>
                      <dd className="mt-0.5 font-medium text-slate-900">
                        {trackedTicket.queue_name}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-slate-500">Last Updated</dt>
                      <dd className="mt-0.5 font-mono text-slate-900 tabular-nums">
                        {formatDateTime(trackedTicket.updated_at)}
                      </dd>
                    </div>
                  </dl>

                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      Messages ({trackedTicket.messages.length})
                    </div>
                    <div className="mt-2 space-y-2">
                      {trackedTicket.messages.map((msg) => (
                        <div
                          key={msg.id}
                          className="rounded border border-slate-200 bg-[#F8FAFC] p-3 text-xs"
                        >
                          <div className="flex items-center justify-between text-[11px] text-slate-500">
                            <span className="font-medium uppercase tracking-wide text-slate-700">
                              {msg.sender_type}
                            </span>
                            <span className="font-mono tabular-nums">
                              {formatDateTime(msg.created_at)}
                            </span>
                          </div>
                          <p className="mt-1.5 whitespace-pre-wrap text-slate-800 leading-relaxed">
                            {msg.body}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                </section>
              )}
            </>
          )}
        </div>
      </main>

      {/* Subtle Public Footer */}
      <footer className="border-t border-slate-200 bg-white px-4 py-3">
        <div className="mx-auto max-w-5xl flex items-center justify-between text-xs text-slate-500">
          <span>Cehpoint Customer Support Portal</span>
          <Link to="/login" className="text-slate-500 hover:text-slate-900 underline-offset-2 hover:underline">
            Cehpoint Staff Login
          </Link>
        </div>
      </footer>
    </div>
  );
}
