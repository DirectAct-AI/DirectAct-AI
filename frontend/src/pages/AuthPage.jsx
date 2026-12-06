import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, ArrowRight, Check } from 'lucide-react';
import { Logo } from '../components/brand/Logo.jsx';
import { Button } from '../components/ui/Button.jsx';
import { useAuth } from '../store/auth.js';

export function Field({ id, label, hint, error, ...props }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium">{label}</label>
      <input
        id={id}
        className="h-12 w-full rounded-ctl border border-line bg-surface px-3.5 text-[15px] outline-none transition-colors placeholder:text-faint focus:border-ember"
        aria-invalid={!!error}
        aria-describedby={error ? `${id}-err` : hint ? `${id}-hint` : undefined}
        {...props}
      />
      {hint && !error && <p id={`${id}-hint`} className="mt-1.5 text-xs text-faint">{hint}</p>}
      {error && <p id={`${id}-err`} className="mt-1.5 text-xs text-danger">{error}</p>}
    </div>
  );
}

export default function AuthPage({ mode }) {
  const signup = mode === 'signup';
  const { login, register, error, clearError } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '' });
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [local, setLocal] = useState({});

  useEffect(() => { clearError(); setLocal({}); }, [mode, clearError]);
  useEffect(() => { document.title = signup ? 'Create account — Direct Act' : 'Sign in — Direct Act'; }, [signup]);

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (signup && form.name.trim().length < 2) errs.name = 'Please enter your name.';
    if (!/^\S+@\S+\.\S+$/.test(form.email)) errs.email = 'Enter a valid email address.';
    if (signup && form.password.length < 15) errs.password = 'Use at least 15 characters — a few unrelated words work well.';
    if (!signup && !form.password) errs.password = 'Enter your password.';
    if (signup && form.confirm !== form.password) errs.confirm = 'Passwords do not match.';
    setLocal(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    const ok = signup
      ? await register(form.name.trim(), form.email.trim(), form.password)
      : await login(form.email.trim(), form.password);
    setBusy(false);
    if (ok) navigate(location.state?.from && location.state.from.startsWith('/app') ? location.state.from : '/app', { replace: true });
  };

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1fr_minmax(420px,0.9fr)]">
      <aside className="relative hidden overflow-hidden border-r border-line bg-surface lg:block">
        <div className="grid-texture absolute inset-0" aria-hidden="true" />
        <div className="relative flex h-full flex-col justify-between p-12">
          <Link to="/" aria-label="Direct Act home"><Logo /></Link>
          <div className="max-w-md">
            <h2 className="font-display text-4xl font-semibold leading-tight">Say it. <span className="text-ember">Watch it happen.</span></h2>
            <ul className="mt-8 space-y-4 text-muted">
              {['Works in your own Chrome profile', 'Shows every step while it works', 'Asks before payments, messages and deletions', 'Never reads or types your passwords'].map((t) => (
                <li key={t} className="flex items-center gap-3"><span className="grid size-6 place-items-center rounded-full bg-signal-soft text-signal"><Check size={14} strokeWidth={3} /></span>{t}</li>
              ))}
            </ul>
          </div>
          <p className="text-xs text-faint">© {new Date().getFullYear()} Direct Act</p>
        </div>
      </aside>

      <main className="flex flex-col px-5 py-8 safe-top safe-bottom sm:px-10">
        <Link to="/" aria-label="Direct Act home" className="lg:hidden"><Logo /></Link>
        <div className="m-auto w-full max-w-sm py-10">
          <h1 className="text-fluid-h1 font-semibold">{signup ? 'Create your account' : 'Welcome back'}</h1>
          <p className="mt-2 text-muted">{signup ? 'It takes less than a minute.' : 'Sign in to continue to your workspace.'}</p>

          <form onSubmit={submit} className="mt-8 space-y-4" noValidate>
            {signup && <Field id="signup-name" label="Name" autoComplete="name" value={form.name} onChange={set('name')} error={local.name} />}
            <Field id={signup ? 'signup-email' : 'login-email'} label="Email" type="email" inputMode="email" autoComplete="email"
              value={form.email} onChange={set('email')} error={local.email} />
            <div className="relative">
              <Field id={signup ? 'signup-password' : 'login-password'} label="Password" type={show ? 'text' : 'password'}
                autoComplete={signup ? 'new-password' : 'current-password'} value={form.password} onChange={set('password')}
                error={local.password} hint={signup ? 'At least 15 characters. A short phrase of unrelated words is strong and easy to remember.' : undefined} />
              <button type="button" onClick={() => setShow((v) => !v)} aria-label={show ? 'Hide password' : 'Show password'}
                className="absolute right-1 top-[30px] grid size-10 place-items-center rounded-ctl text-muted hover:text-text">
                {show ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {signup && (
              <Field id="signup-confirm" label="Confirm password" type={show ? 'text' : 'password'} autoComplete="new-password"
                value={form.confirm} onChange={set('confirm')} error={local.confirm} />
            )}
            {error && <p role="alert" className="rounded-ctl border border-danger/30 bg-danger-soft px-3 py-2.5 text-sm text-danger">{error}</p>}
            <Button type="submit" variant="primary" size="lg" className="w-full" loading={busy}>
              {signup ? 'Create account' : 'Sign in'} {!busy && <ArrowRight size={18} />}
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-muted">
            {signup ? 'Already have an account? ' : 'New to Direct Act? '}
            <Link to={signup ? '/login' : '/signup'} className="font-medium text-ember hover:underline">
              {signup ? 'Sign in' : 'Create an account'}
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
