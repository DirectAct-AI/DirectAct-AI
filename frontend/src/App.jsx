import { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { useAuth } from './store/auth.js';
import { useApp, resolveTheme } from './store/app.js';
import { setUnauthorizedHandler } from './lib/api.js';
import { ConfirmHost } from './components/ui/Confirm.jsx';
import { ToastHost } from './components/ui/Toast.jsx';
import { LogoMark } from './components/brand/Logo.jsx';

const Landing = lazy(() => import('./pages/Landing.jsx'));
const AuthPage = lazy(() => import('./pages/AuthPage.jsx'));
const NotFound = lazy(() => import('./pages/NotFound.jsx'));
const AppShell = lazy(() => import('./layouts/AppShell.jsx'));
const Workspace = lazy(() => import('./features/workspace/Workspace.jsx'));
const HistoryPage = lazy(() => import('./features/history/HistoryPage.jsx'));
const DocumentsPage = lazy(() => import('./features/documents/DocumentsPage.jsx'));
const BrowserPage = lazy(() => import('./features/browser/BrowserPage.jsx'));
const SettingsPage = lazy(() => import('./features/settings/SettingsPage.jsx'));

export function FullScreenLoader({ label = 'Loading Direct Act' }) {
  return (
    <div className="grid min-h-dvh place-items-center bg-bg" role="status" aria-label={label}>
      <div className="flex flex-col items-center gap-4">
        <LogoMark size={44} />
        <div className="h-0.5 w-24 overflow-hidden rounded-full bg-raised">
          <div className="h-full w-1/3 animate-[da-slide_1.1s_ease-in-out_infinite] rounded-full bg-ember" />
        </div>
      </div>
      <style>{'@keyframes da-slide{0%{transform:translateX(-100%)}100%{transform:translateX(300%)}}'}</style>
    </div>
  );
}

function RequireAuth({ children }) {
  const status = useAuth((s) => s.status);
  const location = useLocation();
  if (status === 'checking') return <FullScreenLoader />;
  if (status !== 'authenticated') return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return children;
}

function GuestOnly({ children }) {
  const status = useAuth((s) => s.status);
  if (status === 'checking') return <FullScreenLoader />;
  if (status === 'authenticated') return <Navigate to="/app" replace />;
  return children;
}

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return null;
}

export default function App() {
  const check = useAuth((s) => s.check);
  const themePref = useApp((s) => s.themePref);

  useEffect(() => {
    setUnauthorizedHandler(() => useAuth.getState().logout());
    check();
  }, [check]);

  useEffect(() => {
    document.documentElement.dataset.theme = resolveTheme(themePref);
    if (themePref !== 'system') return undefined;
    const mq = matchMedia('(prefers-color-scheme: dark)');
    const on = () => { document.documentElement.dataset.theme = resolveTheme('system'); };
    mq.addEventListener('change', on);
    return () => mq.removeEventListener('change', on);
  }, [themePref]);

  return (
    <BrowserRouter>
      <ScrollToTop />
      <Suspense fallback={<FullScreenLoader />}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<GuestOnly><AuthPage mode="login" /></GuestOnly>} />
          <Route path="/signup" element={<GuestOnly><AuthPage mode="signup" /></GuestOnly>} />
          <Route path="/dashboard" element={<Navigate to="/app" replace />} />
          <Route path="/about" element={<Navigate to="/#how" replace />} />
          <Route path="/contact" element={<Navigate to="/" replace />} />
          <Route path="/app" element={<RequireAuth><AppShell /></RequireAuth>}>
            <Route index element={<Workspace />} />
            <Route path="c/:sessionId" element={<Workspace />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="documents" element={<DocumentsPage />} />
            <Route path="browser" element={<BrowserPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Suspense>
      <ConfirmHost />
      <ToastHost />
    </BrowserRouter>
  );
}
