import { Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { RequireStaffAuth } from './components/RequireStaffAuth';
import { AdminRulesPage } from './pages/AdminRulesPage';
import { CustomerPortalPage } from './pages/CustomerPortalPage';
import { LoginPage } from './pages/LoginPage';
import { ReportsPage } from './pages/ReportsPage';
import { WorkspacePage } from './pages/WorkspacePage';

export function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/" element={<CustomerPortalPage />} />
        <Route path="/submit" element={<CustomerPortalPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/workspace"
          element={
            <RequireStaffAuth>
              <WorkspacePage />
            </RequireStaffAuth>
          }
        />
        <Route
          path="/reports"
          element={
            <RequireStaffAuth>
              <ReportsPage />
            </RequireStaffAuth>
          }
        />
        <Route
          path="/admin/rules"
          element={
            <RequireStaffAuth>
              <AdminRulesPage />
            </RequireStaffAuth>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}

export default App;
