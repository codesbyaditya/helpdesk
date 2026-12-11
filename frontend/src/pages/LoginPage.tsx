import { FormEvent, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Lock } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export function LoginPage() {
  const { user, loading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = (location.state as { from?: string } | null)?.from || '/workspace';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!loading && user) {
    return <Navigate to={redirectTo} replace />;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    const normalized = email.trim().toLowerCase();
    if (!normalized.endsWith('@cehpoint.co.in')) {
      setError('Staff login is restricted to @cehpoint.co.in email addresses.');
      return;
    }

    setSubmitting(true);
    try {
      await login(normalized, password);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to sign in.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-slate-900">
      <header className="h-12 shrink-0 border-b border-slate-200 bg-white px-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="h-6 w-6 rounded bg-slate-900 text-white flex items-center justify-center font-mono text-xs font-semibold">
            C
          </div>
          <span className="text-sm font-semibold tracking-tight text-slate-900">
            Cehpoint Staff Access
          </span>
        </div>

        <Link
          to="/submit"
          className="text-xs font-medium text-slate-600 hover:text-slate-900"
        >
          Customer Portal
        </Link>
      </header>

      <main className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="w-full max-w-sm">
          <div className="rounded-md border border-slate-200 bg-white p-6">
            <div className="flex items-center gap-2 text-slate-900">
              <Lock className="h-4 w-4 text-slate-500" />
              <h1 className="text-base font-semibold tracking-tight">
                Sign in to Employee Workspace
              </h1>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Authorized Cehpoint staff only (<span className="font-mono">@cehpoint.co.in</span>).
            </p>

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              {error && (
                <div
                  role="alert"
                  className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800"
                >
                  {error}
                </div>
              )}

              <div>
                <label htmlFor="staff_email" className="block text-xs font-medium text-slate-700">
                  Cehpoint Email
                </label>
                <input
                  id="staff_email"
                  name="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="agent@cehpoint.co.in"
                  className="mt-1.5 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                />
              </div>

              <div>
                <label
                  htmlFor="staff_password"
                  className="block text-xs font-medium text-slate-700"
                >
                  Password
                </label>
                <input
                  id="staff_password"
                  name="password"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className="mt-1.5 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {submitting ? 'Signing in...' : 'Sign In'}
              </button>
            </form>
          </div>

          <div className="mt-4 text-center text-xs text-slate-500">
            <Link to="/submit" className="hover:text-slate-900 hover:underline underline-offset-2">
              Back to Customer Support Portal
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
