import { FormEvent, useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowDown, ArrowUp, Pencil, Plus, ShieldAlert, Trash2, X } from 'lucide-react';
import {
  ApiError,
  createRoutingRule,
  deleteRoutingRule,
  fetchAdminSettings,
  fetchQueues,
  fetchRoutingRules,
  reorderRoutingRules,
  updateAdminSettings,
  updateRoutingRule,
} from '../api/client';
import { StaffHeader } from '../components/StaffHeader';
import { useAuth } from '../context/AuthContext';
import type { QueueItem, RoutingRuleItem, RoutingRulePayload } from '../types/ticket';

const CATEGORY_OPTIONS = [
  { value: 'any', label: 'Any Category' },
  { value: 'billing', label: 'Billing' },
  { value: 'technical', label: 'Technical' },
  { value: 'security_incident', label: 'Security Incident' },
  { value: 'account', label: 'Account' },
  { value: 'other', label: 'Other' },
];

const URGENCY_OPTIONS = [
  { value: 'any', label: 'Any Urgency' },
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'critical', label: 'Critical' },
];

const LANGUAGE_OPTIONS = [
  { value: 'any', label: 'Any Language' },
  { value: 'en', label: 'English (en)' },
  { value: 'hi', label: 'Hindi (hi)' },
  { value: 'bn', label: 'Bangla (bn)' },
  { value: 'hinglish', label: 'Hinglish (hinglish)' },
  { value: 'banglish', label: 'Banglish (banglish)' },
];

export function AdminRulesPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [rules, setRules] = useState<RoutingRuleItem[]>([]);
  const [queues, setQueues] = useState<QueueItem[]>([]);
  const [thresholdInput, setThresholdInput] = useState<string>('0.75');
  const [savingThreshold, setSavingThreshold] = useState(false);
  const [thresholdMsg, setThresholdMsg] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add/Edit Modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<RoutingRuleItem | null>(null);
  const [formPriority, setFormPriority] = useState<number>(10);
  const [formCategory, setFormCategory] = useState<string>('any');
  const [formUrgency, setFormUrgency] = useState<string>('any');
  const [formLanguage, setFormLanguage] = useState<string>('any');
  const [formQueueId, setFormQueueId] = useState<number>(0);
  const [formActive, setFormActive] = useState<boolean>(true);
  const [savingRule, setSavingRule] = useState(false);
  const [ruleFormError, setRuleFormError] = useState<string | null>(null);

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

  const loadData = useCallback(async () => {
    if (user?.role !== 'admin') {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [rulesData, queuesData, settingsData] = await Promise.all([
        fetchRoutingRules(),
        fetchQueues(),
        fetchAdminSettings(),
      ]);
      setRules(rulesData);
      setQueues(queuesData);
      setThresholdInput(String(settingsData.confidence_threshold));
      if (queuesData.length > 0) {
        setFormQueueId((prev) => (prev > 0 ? prev : queuesData[0].id));
      }
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to load routing rules.');
    } finally {
      setLoading(false);
    }
  }, [user?.role, handleAuthFailure]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleSaveThreshold(e: FormEvent) {
    e.preventDefault();
    setThresholdMsg(null);
    setError(null);

    const parsed = Number.parseFloat(thresholdInput);
    if (Number.isNaN(parsed) || parsed < 0 || parsed > 1) {
      setError('Confidence threshold must be a number between 0.00 and 1.00.');
      return;
    }

    setSavingThreshold(true);
    try {
      const updated = await updateAdminSettings(parsed);
      setThresholdInput(String(updated.confidence_threshold));
      setThresholdMsg(`Threshold saved (${Math.round(updated.confidence_threshold * 100)}%)`);
      setTimeout(() => setThresholdMsg(null), 2500);
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to update threshold.');
    } finally {
      setSavingThreshold(false);
    }
  }

  function openAddModal() {
    setEditingRule(null);
    const maxPriority = rules.reduce((max, r) => Math.max(max, r.priority_order), 0);
    setFormPriority(maxPriority + 10);
    setFormCategory('any');
    setFormUrgency('any');
    setFormLanguage('any');
    setFormQueueId(queues[0]?.id ?? 0);
    setFormActive(true);
    setRuleFormError(null);
    setModalOpen(true);
  }

  function openEditModal(rule: RoutingRuleItem) {
    setEditingRule(rule);
    setFormPriority(rule.priority_order);
    setFormCategory(rule.condition_category || 'any');
    setFormUrgency(rule.condition_urgency || 'any');
    setFormLanguage(rule.condition_language || 'any');
    setFormQueueId(rule.target_queue_id);
    setFormActive(rule.is_active);
    setRuleFormError(null);
    setModalOpen(true);
  }

  async function handleSaveRule(e: FormEvent) {
    e.preventDefault();
    setRuleFormError(null);
    setSavingRule(true);

    const payload: RoutingRulePayload = {
      priority_order: Number(formPriority) || 10,
      condition_category: formCategory,
      condition_urgency: formUrgency,
      condition_language: formLanguage,
      target_queue_id: Number(formQueueId),
      is_active: formActive,
    };

    try {
      if (editingRule) {
        const updated = await updateRoutingRule(editingRule.id, payload);
        setRules((prev) =>
          prev
            .map((r) => (r.id === updated.id ? updated : r))
            .sort((a, b) => a.priority_order - b.priority_order || a.id - b.id)
        );
      } else {
        const created = await createRoutingRule(payload);
        setRules((prev) =>
          [...prev, created].sort(
            (a, b) => a.priority_order - b.priority_order || a.id - b.id
          )
        );
      }
      setModalOpen(false);
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setRuleFormError(err instanceof Error ? err.message : 'Unable to save rule.');
    } finally {
      setSavingRule(false);
    }
  }

  async function handleToggleActive(rule: RoutingRuleItem) {
    try {
      const updated = await updateRoutingRule(rule.id, { is_active: !rule.is_active });
      setRules((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Unable to toggle rule.');
    }
  }

  async function handleMoveRule(index: number, direction: -1 | 1) {
    const targetIdx = index + direction;
    if (targetIdx < 0 || targetIdx >= rules.length) return;

    const reordered = [...rules];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(targetIdx, 0, moved);

    try {
      const updated = await reorderRoutingRules(reordered.map((r) => r.id));
      setRules(updated);
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to reorder rules.');
    }
  }

  async function handleDeleteRule(rule: RoutingRuleItem) {
    try {
      await deleteRoutingRule(rule.id);
      setRules((prev) => prev.filter((r) => r.id !== rule.id));
    } catch (err) {
      if (handleAuthFailure(err)) return;
      setError(err instanceof Error ? err.message : 'Failed to delete rule.');
    }
  }

  if (user && user.role !== 'admin') {
    return (
      <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-slate-900">
        <StaffHeader />
        <main className="flex-1 flex items-center justify-center px-4">
          <div className="max-w-md rounded-md border border-slate-200 bg-white p-6 text-center">
            <ShieldAlert className="mx-auto h-6 w-6 text-amber-600" />
            <h1 className="mt-2.5 text-sm font-semibold text-slate-900">
              Administrator Access Required
            </h1>
            <p className="mt-1 text-xs text-slate-600">
              Routing rules and triage thresholds can only be modified by Cehpoint Admins.
            </p>
            <div className="mt-4">
              <Link
                to="/workspace"
                className="inline-flex items-center rounded bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                Return to Workspace
              </Link>
            </div>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-slate-900">
      <StaffHeader />

      <main className="flex-1 px-6 py-6">
        <div className="mx-auto max-w-5xl space-y-5">
          <div>
            <h1 className="text-base font-semibold tracking-tight text-slate-900">
              Routing Rules &amp; Triage Threshold
            </h1>
            <p className="mt-0.5 text-xs text-slate-600">
              Tickets below the confidence threshold route automatically to Triage. Higher-confidence
              tickets evaluate active rules from lowest priority number to highest.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800"
            >
              {error}
            </div>
          )}

          {/* Confidence Threshold Card */}
          <section className="rounded-md border border-slate-200 bg-white p-4">
            <form
              onSubmit={handleSaveThreshold}
              className="flex flex-wrap items-center justify-between gap-4"
            >
              <div>
                <div className="text-xs font-semibold text-slate-900">
                  Low-Confidence Triage Threshold
                </div>
                <p className="mt-0.5 text-xs text-slate-500">
                  Tickets with classifier confidence below{' '}
                  <span className="font-mono font-medium text-slate-800">
                    {thresholdInput}
                  </span>{' '}
                  ({Math.round((Number.parseFloat(thresholdInput) || 0) * 100)}%) are forced into{' '}
                  <span className="font-medium text-slate-800">Triage</span>.
                </p>
              </div>

              <div className="flex items-center gap-3">
                <input
                  type="range"
                  min="0.10"
                  max="0.99"
                  step="0.01"
                  value={Number.parseFloat(thresholdInput) || 0.75}
                  onChange={(e) => setThresholdInput(e.target.value)}
                  className="w-36 accent-slate-900"
                  aria-label="Confidence threshold slider"
                />
                <input
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={thresholdInput}
                  onChange={(e) => setThresholdInput(e.target.value)}
                  className="w-20 rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                  aria-label="Confidence threshold numeric input"
                />
                <button
                  type="submit"
                  disabled={savingThreshold}
                  className="rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
                >
                  {savingThreshold ? 'Saving...' : 'Save Threshold'}
                </button>
                {thresholdMsg && (
                  <span className="text-xs font-medium text-emerald-700">{thresholdMsg}</span>
                )}
              </div>
            </form>
          </section>

          {/* Routing Rules Table */}
          <section className="rounded-md border border-slate-200 bg-white overflow-hidden">
            <div className="border-b border-slate-200 px-4 py-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-semibold text-slate-900">Active &amp; Fallback Rules</h2>
                <span className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
                  {rules.length}
                </span>
              </div>

              <button
                type="button"
                onClick={openAddModal}
                className="inline-flex items-center gap-1 rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Rule
              </button>
            </div>

            {loading ? (
              <div className="p-8 text-center text-xs text-slate-500">Loading rules...</div>
            ) : rules.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-500">
                No routing rules configured.
              </div>
            ) : (
              <table className="w-full border-collapse text-left">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5 w-28">Priority</th>
                    <th className="px-4 py-2.5">Category</th>
                    <th className="px-4 py-2.5">Urgency</th>
                    <th className="px-4 py-2.5">Language</th>
                    <th className="px-4 py-2.5">Target Queue</th>
                    <th className="px-4 py-2.5 w-28">Status</th>
                    <th className="px-4 py-2.5 w-28 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 text-xs">
                  {rules.map((rule, index) => (
                    <tr
                      key={rule.id}
                      className={rule.is_active ? 'bg-white' : 'bg-slate-50/70 text-slate-400'}
                    >
                      <td className="px-4 py-2.5">
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono font-semibold text-slate-800 tabular-nums w-8">
                            #{rule.priority_order}
                          </span>
                          <div className="flex items-center gap-0.5">
                            <button
                              type="button"
                              onClick={() => void handleMoveRule(index, -1)}
                              disabled={index === 0}
                              aria-label="Move rule up"
                              className="rounded border border-slate-200 bg-white p-0.5 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                            >
                              <ArrowUp className="h-3 w-3" />
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleMoveRule(index, 1)}
                              disabled={index === rules.length - 1}
                              aria-label="Move rule down"
                              className="rounded border border-slate-200 bg-white p-0.5 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                            >
                              <ArrowDown className="h-3 w-3" />
                            </button>
                          </div>
                        </div>
                      </td>

                      <td className="px-4 py-2.5">
                        <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-800">
                          {rule.condition_category}
                        </span>
                      </td>

                      <td className="px-4 py-2.5">
                        <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-800">
                          {rule.condition_urgency}
                        </span>
                      </td>

                      <td className="px-4 py-2.5">
                        <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-800">
                          {rule.condition_language}
                        </span>
                      </td>

                      <td className="px-4 py-2.5 font-medium text-slate-900">
                        {rule.target_queue_name}
                      </td>

                      <td className="px-4 py-2.5">
                        <button
                          type="button"
                          onClick={() => void handleToggleActive(rule)}
                          className={`rounded border px-2 py-0.5 text-[11px] font-medium transition-colors ${
                            rule.is_active
                              ? 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                              : 'border-slate-200 bg-slate-100 text-slate-600 hover:bg-slate-200'
                          }`}
                        >
                          {rule.is_active ? 'Active' : 'Inactive'}
                        </button>
                      </td>

                      <td className="px-4 py-2.5 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => openEditModal(rule)}
                            aria-label="Edit rule"
                            className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleDeleteRule(rule)}
                            aria-label="Delete rule"
                            className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        </div>
      </main>

      {/* Add / Edit Rule Modal */}
      {modalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="rule-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 px-4"
        >
          <div className="w-full max-w-md rounded-md border border-slate-200 bg-white">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
              <h2 id="rule-modal-title" className="text-sm font-semibold text-slate-900">
                {editingRule ? `Edit Rule #${editingRule.priority_order}` : 'Add Routing Rule'}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                aria-label="Close modal"
                className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSaveRule} className="p-5 space-y-4 text-xs">
              {ruleFormError && (
                <div
                  role="alert"
                  className="rounded border border-rose-200 bg-rose-50 px-3 py-2 font-medium text-rose-800"
                >
                  {ruleFormError}
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="rule_priority" className="block font-medium text-slate-700">
                    Priority Order
                  </label>
                  <input
                    id="rule_priority"
                    type="number"
                    min={1}
                    max={9999}
                    required
                    value={formPriority}
                    onChange={(e) => setFormPriority(Number(e.target.value))}
                    className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 font-mono text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                  />
                </div>

                <div>
                  <label htmlFor="rule_queue" className="block font-medium text-slate-700">
                    Target Queue
                  </label>
                  <select
                    id="rule_queue"
                    value={formQueueId}
                    onChange={(e) => setFormQueueId(Number(e.target.value))}
                    className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                  >
                    {queues.map((q) => (
                      <option key={q.id} value={q.id}>
                        {q.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="rule_category" className="block font-medium text-slate-700">
                  Condition: Category
                </label>
                <select
                  id="rule_category"
                  value={formCategory}
                  onChange={(e) => setFormCategory(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                >
                  {CATEGORY_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="rule_urgency" className="block font-medium text-slate-700">
                    Condition: Urgency
                  </label>
                  <select
                    id="rule_urgency"
                    value={formUrgency}
                    onChange={(e) => setFormUrgency(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                  >
                    {URGENCY_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="rule_language" className="block font-medium text-slate-700">
                    Condition: Language
                  </label>
                  <select
                    id="rule_language"
                    value={formLanguage}
                    onChange={(e) => setFormLanguage(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                  >
                    {LANGUAGE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <label className="inline-flex items-center gap-2 font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={formActive}
                  onChange={(e) => setFormActive(e.target.checked)}
                  className="rounded border-slate-300 text-slate-900 focus:ring-slate-900"
                />
                Rule is active
              </label>

              <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded border border-slate-300 bg-white px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingRule}
                  className="rounded bg-slate-900 px-3.5 py-1.5 font-medium text-white hover:bg-slate-800 disabled:opacity-60"
                >
                  {savingRule ? 'Saving...' : editingRule ? 'Save Changes' : 'Create Rule'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
