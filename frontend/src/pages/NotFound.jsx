import { Link } from 'react-router-dom';
import { Logo } from '../components/brand/Logo.jsx';

export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-items-center px-6 text-center">
      <div>
        <Logo className="justify-center" />
        <p className="mt-10 font-display text-6xl font-semibold text-ember">404</p>
        <h1 className="mt-3 text-2xl font-semibold">This page doesn’t exist.</h1>
        <p className="mt-2 text-muted">The link may be old or mistyped.</p>
        <Link to="/" className="mt-6 inline-flex h-11 items-center rounded-ctl bg-ember px-5 font-medium text-on-ember">Go home</Link>
      </div>
    </main>
  );
}
