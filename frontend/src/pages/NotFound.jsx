import { Link } from 'react-router-dom';
import { motion } from 'motion/react';
import Seo from '../site/Seo.jsx';
import { Container } from '../site/ui.jsx';

/** Branded 404 inside the public site layout: the trace runs out where the page should be. */
export default function NotFound() {
  return (
    <section className="relative overflow-hidden">
      <Seo title="Page not found — Direct Act" description="This page does not exist." noindex />
      <div className="grid-texture pointer-events-none absolute inset-0 -z-10" aria-hidden="true" />
      <Container className="flex min-h-[62vh] flex-col items-center justify-center py-20 text-center">
        <svg viewBox="0 0 220 24" className="h-6 w-56 text-ember" aria-hidden="true">
          <circle cx="8" cy="12" r="5" className="fill-signal" />
          <motion.path d="M16 12 H150" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"
            initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.8 }} />
          <motion.path d="M162 12 H176 M188 12 H196 M206 12 H210" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" className="opacity-50"
            initial={{ opacity: 0 }} animate={{ opacity: 0.5 }} transition={{ delay: 0.8 }} />
        </svg>
        <p className="mt-8 font-display text-7xl font-semibold text-ember sm:text-8xl">404</p>
        <h1 className="mt-4 text-2xl font-semibold sm:text-3xl">This page doesn’t exist.</h1>
        <p className="mt-3 max-w-md text-muted">The link may be old or mistyped. Even Direct Act can’t act on a page that isn’t there.</p>
        <div className="mt-8 flex flex-col gap-3 sm:flex-row">
          <Link to="/" className="inline-flex h-11 items-center justify-center rounded-[10px] bg-ember px-5 font-semibold text-on-ember">Go to the homepage</Link>
          <Link to="/faq" className="inline-flex h-11 items-center justify-center rounded-[10px] border border-line px-5 font-medium">Read the FAQ</Link>
        </div>
      </Container>
    </section>
  );
}
