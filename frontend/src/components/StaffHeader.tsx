import { NavLink, useNavigate } from 'react-router-dom';
import { LogOut } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export function StaffHeader() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate('/login', { replace: true });
  }

  const navClass = ({ isActive }: { isActive: boolean }) =>
    `rounded px-2.5 py-1 text-xs font-medium transition-colors ${
      isActive
        ? 'bg-slate-900 text-white'
        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
    }`;

  return (
    <header className="h-12 shrink-0 border-b border-slate-200 bg-white px-4 flex items-center justify-between">
      <div className="flex items-center gap-5">
        <div className="flex items-center gap-2.5">
          <div className="h-6 w-6 rounded bg-slate-900 text-white flex items-center justify-center font-mono text-xs font-semibold">
            C
          </div>
          <span className="text-sm font-semibold tracking-tight text-slate-900">
            Cehpoint Support Desk
          </span>
        </div>

        <nav className="flex items-center gap-1" aria-label="Employee workspace navigation">
          <NavLink to="/workspace" className={navClass}>
            Workspace
          </NavLink>
          <NavLink to="/reports" className={navClass}>
            Reports
          </NavLink>
          {user?.role === 'admin' && (
            <NavLink to="/admin/rules" className={navClass}>
              Routing Rules
            </NavLink>
          )}
        </nav>
      </div>

      <div className="flex items-center gap-3 text-xs">
        {user && (
          <div className="flex items-center gap-2">
            <span className="font-medium text-slate-900">{user.name}</span>
            <span
              className={`rounded border px-1.5 py-0.5 text-[11px] font-medium uppercase tracking-wide ${
                user.role === 'admin'
                  ? 'border-slate-300 bg-slate-900 text-white'
                  : 'border-slate-200 bg-slate-100 text-slate-700'
              }`}
            >
              {user.role === 'admin' ? 'Admin' : 'Agent'}
            </span>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-slate-900"
            >
              <LogOut className="h-3.5 w-3.5 text-slate-500" />
              Logout
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
