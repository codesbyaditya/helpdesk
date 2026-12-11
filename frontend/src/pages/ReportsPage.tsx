import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { ApiError, fetchReportsSummary } from '../api/client';
import { StaffHeader } from '../components/StaffHeader';
import { useAuth } from '../context/AuthContext';
import type { ReportsSummary } from '../types/ticket';

const LANGUAGE_LABELS: Record<string, string> = {
  en: 'English',
  english: 'English',
  hi: 'Hindi (Devanagari)',
  hindi: 'Hindi (Devanagari)',
  bn: 'Bangla (Bengali)',
  bangla: 'Bangla (Bengali)',
  hinglish: 'Hinglish (Latin)',
  banglish: 'Banglish (Latin)',
  unclassified: 'Unclassified',
};

const CATEGORY_LABELS: Record<string, string> = {
  billing: 'Billing',
  technical: 'Technical',
  security_incident: 'Security Incident',
  account: 'Account',
  other: 'Other',
  unclassified: 'Unclassified',
};

export function ReportsPage() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  const [summary, setSummary] = useState<ReportsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [accuracyView, setAccuracyView] = useState<'live' | 'benchmark'>('live');

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchReportsSummary();
      setSummary(data);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        logout();
        navigate('/login', { replace: true });
        return;
      }
      setError(err instanceof Error ? err.message : 'Failed to load reports.');
    } finally {
      setLoading(false);
    }
  }, [logout, navigate]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  const activeCount = summary
    ? summary.open_count + summary.in_progress_count + summary.waiting_count
    : 0;

  const maxLangCount = summary
    ? Math.max(1, ...summary.volume_by_language.map((item) => item.count))
    : 1;

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-slate-900">
      <StaffHeader />

      <main className="flex-1 px-6 py-6">
        <div className="mx-auto max-w-6xl space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-base font-semibold tracking-tight text-slate-900">
                Helpdesk Reports &amp; Routing Analytics
              </h1>
              <p className="mt-0.5 text-xs text-slate-600">
                Live ticket volume, response latency, SLA health, and multilingual routing accuracy.
              </p>
            </div>

            <button
              type="button"
              onClick={() => void loadSummary()}
              className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800"
            >
              {error}
            </div>
          )}

          {loading && !summary ? (
            <div className="rounded-md border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
              Loading report metrics...
            </div>
          ) : (
            summary && (
              <>
                {/* KPI Summary Cards */}
                <section
                  aria-label="KPI summary"
                  className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
                >
                  <div className="rounded-md border border-slate-200 bg-white p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      Total Tickets
                    </div>
                    <div className="mt-2 font-mono text-2xl font-semibold text-slate-900 tabular-nums">
                      {summary.total_tickets}
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {summary.sla_breached_count} SLA breached
                    </div>
                  </div>

                  <div className="rounded-md border border-slate-200 bg-white p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      Open vs. Resolved
                    </div>
                    <div className="mt-2 flex items-baseline gap-2 font-mono text-2xl font-semibold text-slate-900 tabular-nums">
                      <span>{activeCount}</span>
                      <span className="text-sm font-normal text-slate-400">/</span>
                      <span className="text-emerald-700">{summary.resolved_count}</span>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      Open {summary.open_count} &middot; In Progress {summary.in_progress_count}{' '}
                      &middot; Waiting {summary.waiting_count}
                    </div>
                  </div>

                  <div className="rounded-md border border-slate-200 bg-white p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      Avg First Response Time
                    </div>
                    <div className="mt-2 font-mono text-2xl font-semibold text-slate-900 tabular-nums">
                      {summary.avg_first_response_minutes !== null
                        ? `${summary.avg_first_response_minutes}m`
                        : '—'}
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {summary.avg_first_response_minutes !== null
                        ? 'Time to first public agent reply'
                        : 'Awaiting first public agent reply'}
                    </div>
                  </div>

                  <div className="rounded-md border border-slate-200 bg-white p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      Overall Routing Accuracy
                    </div>
                    <div className="mt-2 font-mono text-2xl font-semibold text-slate-900 tabular-nums">
                      {summary.overall_routing_accuracy_pct !== null
                        ? `${summary.overall_routing_accuracy_pct}%`
                        : '—'}
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {summary.corrected_routing_count} of {summary.classified_tickets_count}{' '}
                      classified tickets corrected
                    </div>
                  </div>
                </section>

                {/* Two-Column Breakdown: Language/Script & Category/Urgency */}
                <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                  {/* Volume by Language & Script */}
                  <section className="rounded-md border border-slate-200 bg-white p-5">
                    <h2 className="text-sm font-semibold text-slate-900">
                      Volume by Language &amp; Script
                    </h2>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Distribution across detected customer languages and scripts.
                    </p>

                    <div className="mt-4 space-y-3.5">
                      {summary.volume_by_language.map((item) => {
                        const pct = Math.round((item.count / maxLangCount) * 100);
                        const scriptEntries = Object.entries(item.scripts);
                        return (
                          <div key={item.language}>
                            <div className="flex items-center justify-between text-xs">
                              <div className="flex items-center gap-2">
                                <span className="font-medium text-slate-900">
                                  {LANGUAGE_LABELS[item.language] ?? item.language}
                                </span>
                                {scriptEntries.map(([script, cnt]) => (
                                  <span
                                    key={script}
                                    className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] text-slate-600"
                                  >
                                    {script}: {cnt}
                                  </span>
                                ))}
                              </div>
                              <span className="font-mono font-semibold text-slate-900 tabular-nums">
                                {item.count}
                              </span>
                            </div>
                            <div className="mt-1.5 h-2 w-full rounded bg-slate-100 overflow-hidden">
                              <div
                                className="h-full rounded bg-slate-900 transition-all"
                                style={{ width: `${item.count > 0 ? Math.max(4, pct) : 0}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </section>

                  {/* Volume by Category & Urgency */}
                  <section className="rounded-md border border-slate-200 bg-white overflow-hidden">
                    <div className="border-b border-slate-200 px-5 py-4">
                      <h2 className="text-sm font-semibold text-slate-900">
                        Volume by Category &amp; Urgency
                      </h2>
                      <p className="mt-0.5 text-xs text-slate-500">
                        Breakdown across ticket departments and SLA urgency tiers.
                      </p>
                    </div>

                    <table className="w-full border-collapse text-left text-xs">
                      <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        <tr>
                          <th className="px-4 py-2.5">Category</th>
                          <th className="px-3 py-2.5 text-right">Low</th>
                          <th className="px-3 py-2.5 text-right">Medium</th>
                          <th className="px-3 py-2.5 text-right">High</th>
                          <th className="px-3 py-2.5 text-right">Critical</th>
                          <th className="px-4 py-2.5 text-right">Total</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200 font-mono tabular-nums">
                        {summary.volume_by_category.map((row) => (
                          <tr key={row.category} className="bg-white">
                            <td className="px-4 py-2.5 font-sans font-medium text-slate-900">
                              {CATEGORY_LABELS[row.category] ?? row.category}
                            </td>
                            <td className="px-3 py-2.5 text-right text-slate-600">{row.low}</td>
                            <td className="px-3 py-2.5 text-right text-sky-700">{row.medium}</td>
                            <td className="px-3 py-2.5 text-right text-amber-700">{row.high}</td>
                            <td className="px-3 py-2.5 text-right text-rose-700">{row.critical}</td>
                            <td className="px-4 py-2.5 text-right font-semibold text-slate-900">
                              {row.count}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </section>
                </div>

                {/* Per-Language Routing Accuracy + 600-Ticket Benchmark Toggle */}
                <section className="rounded-md border border-slate-200 bg-white overflow-hidden">
                  <div className="border-b border-slate-200 px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h2 className="text-sm font-semibold text-slate-900">
                        Per-Language Routing Accuracy
                      </h2>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {accuracyView === 'live'
                          ? 'Calculated from live workspace tickets minus agent queue/category corrections.'
                          : 'Day 2 evaluation benchmark across 600 labelled synthetic tickets.'}
                      </p>
                    </div>

                    <div className="inline-flex rounded border border-slate-200 bg-slate-50 p-0.5 text-xs">
                      <button
                        type="button"
                        onClick={() => setAccuracyView('live')}
                        className={`rounded px-3 py-1 font-medium transition-colors ${
                          accuracyView === 'live'
                            ? 'bg-white text-slate-900 shadow-sm'
                            : 'text-slate-600 hover:text-slate-900'
                        }`}
                      >
                        Live Workspace
                      </button>
                      <button
                        type="button"
                        onClick={() => setAccuracyView('benchmark')}
                        className={`rounded px-3 py-1 font-medium transition-colors ${
                          accuracyView === 'benchmark'
                            ? 'bg-white text-slate-900 shadow-sm'
                            : 'text-slate-600 hover:text-slate-900'
                        }`}
                      >
                        600-Ticket Benchmark
                      </button>
                    </div>
                  </div>

                  {accuracyView === 'live' ? (
                    <table className="w-full border-collapse text-left text-xs">
                      <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        <tr>
                          <th className="px-5 py-2.5">Language</th>
                          <th className="px-4 py-2.5 text-right">Classified Tickets</th>
                          <th className="px-4 py-2.5 text-right">Agent Corrections</th>
                          <th className="px-5 py-2.5 text-right">Routing Accuracy</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200">
                        {summary.per_language_accuracy.map((row) => (
                          <tr key={row.language}>
                            <td className="px-5 py-2.5 font-medium text-slate-900">
                              {LANGUAGE_LABELS[row.language] ?? row.language}
                            </td>
                            <td className="px-4 py-2.5 text-right font-mono tabular-nums text-slate-700">
                              {row.total_tickets}
                            </td>
                            <td className="px-4 py-2.5 text-right font-mono tabular-nums text-slate-700">
                              {row.corrected_tickets}
                            </td>
                            <td className="px-5 py-2.5 text-right font-mono font-semibold tabular-nums text-slate-900">
                              {row.accuracy_pct !== null ? `${row.accuracy_pct}%` : '—'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  ) : summary.benchmark_report ? (
                    <div className="divide-y divide-slate-200">
                      <table className="w-full border-collapse text-left text-xs">
                        <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                          <tr>
                            <th className="px-5 py-2.5">Language (N=120 each)</th>
                            <th className="px-4 py-2.5 text-right">Lang Acc</th>
                            <th className="px-4 py-2.5 text-right">Script Acc</th>
                            <th className="px-4 py-2.5 text-right">Combined Cat Acc</th>
                            <th className="px-4 py-2.5 text-right">5-Fold CV Cat Acc</th>
                            <th className="px-5 py-2.5 text-right">Avg Conf</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-200 font-mono tabular-nums">
                          {Object.entries(summary.benchmark_report.per_language).map(
                            ([langName, stats]) => {
                              const cvStats =
                                summary.benchmark_report?.five_fold_cv_per_language?.[langName];
                              return (
                                <tr key={langName}>
                                  <td className="px-5 py-2.5 font-sans font-medium text-slate-900">
                                    {LANGUAGE_LABELS[langName] ?? langName}
                                  </td>
                                  <td className="px-4 py-2.5 text-right text-slate-800">
                                    {(stats.language_accuracy * 100).toFixed(1)}%
                                  </td>
                                  <td className="px-4 py-2.5 text-right text-slate-800">
                                    {(stats.script_accuracy * 100).toFixed(1)}%
                                  </td>
                                  <td className="px-4 py-2.5 text-right font-semibold text-slate-900">
                                    {(stats.category_accuracy * 100).toFixed(1)}%
                                  </td>
                                  <td className="px-4 py-2.5 text-right text-slate-700">
                                    {cvStats
                                      ? `${(cvStats.category_accuracy * 100).toFixed(1)}%`
                                      : '—'}
                                  </td>
                                  <td className="px-5 py-2.5 text-right text-slate-700">
                                    {stats.avg_confidence.toFixed(2)}
                                  </td>
                                </tr>
                              );
                            }
                          )}
                        </tbody>
                      </table>
                      <div className="bg-slate-50 px-5 py-2.5 text-[11px] text-slate-600 flex flex-wrap items-center justify-between gap-2">
                        <span>
                          Evaluated {summary.benchmark_report.total_tickets} synthetic tickets (mode:{' '}
                          <span className="font-mono">{summary.benchmark_report.mode}</span>)
                        </span>
                        {summary.benchmark_report.five_fold_cv_macro && (
                          <span>
                            5-Fold CV Macro: Lang{' '}
                            {(
                              summary.benchmark_report.five_fold_cv_macro.language_accuracy * 100
                            ).toFixed(1)}
                            % &middot; Cat{' '}
                            {(
                              summary.benchmark_report.five_fold_cv_macro.category_accuracy * 100
                            ).toFixed(1)}
                            % &middot; Urg{' '}
                            {(
                              summary.benchmark_report.five_fold_cv_macro.urgency_accuracy * 100
                            ).toFixed(1)}
                            %
                          </span>
                        )}
                      </div>
                    </div>
                  ) : (
                    <div className="p-6 text-center text-xs text-slate-500">
                      Benchmark accuracy report not found. Run{' '}
                      <span className="font-mono">python -m scripts.evaluate_classifier</span>.
                    </div>
                  )}
                </section>
              </>
            )
          )}
        </div>
      </main>
    </div>
  );
}
