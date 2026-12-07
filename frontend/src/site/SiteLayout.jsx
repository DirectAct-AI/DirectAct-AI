import { Suspense, useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { AnimatePresence, motion } from 'motion/react';
import { Menu, X } from 'lucide-react';
import { Logo } from '../components/brand/Logo.jsx';
import { cx } from '../lib/format.js';
import { CREATORS, GUIDANCE_PHRASE, INSTITUTION } from './content.js';
import Intro from './Intro.jsx';
import Seo from './Seo.jsx';
import { Container, usePrimaryCta } from './ui.jsx';

const NAV = [
  { to: '/features', label: 'Features' },
  { to: '/how-it-works', label: 'How it works' },
  { to: '/about', label: 'About' },
  { to: '/creators', label: 'Our creators' },
  { to: '/contact', label: 'Contact' },
];

function SiteNav() {
  const cta = usePrimaryCta();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const { pathname } = useLocation();

  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on();
    window.addEventListener('scroll', on, { passive: true });
    return () => window.removeEventListener('scroll', on);
  }, []);
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') setOpen(false); };
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', onKey);
    return () => { document.body.style.overflow = ''; window.removeEventListener('keydown', onKey); };
  }, [open]);

  const link = ({ isActive }) => cx(
    'relative rounded-full px-3.5 py-2 text-sm transition-colors',
    isActive ? 'text-text' : 'text-muted hover:text-text',
  );

  return (
    <header className={cx('sticky top-0 z-50 safe-top transition-[background-color,border-color] duration-300',
      scrolled || open ? 'border-b border-line bg-bg/85 backdrop-blur-xl' : 'border-b border-transparent')}>
      <Container as="nav" className="flex h-16 items-center justify-between gap-4" aria-label="Main">
        <Link to="/" aria-label="Direct Act home" className="shrink-0"><Logo size={30} /></Link>

        <div className="hidden items-center gap-0.5 lg:flex">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} className={link}>
              {({ isActive }) => (
                <>
                  {n.label}
                  {isActive && <motion.span layoutId="nav-dot" className="absolute inset-x-3.5 -bottom-[3px] h-0.5 rounded-full bg-ember" />}
                </>
              )}
            </NavLink>
          ))}
        </div>

        <div className="hidden items-center gap-2 lg:flex">
          {!cta.authed && <Link to="/login" className="rounded-[10px] px-4 py-2 text-sm font-medium text-muted hover:text-text">Sign in</Link>}
          <Link to={cta.to} className="inline-flex h-10 items-center rounded-[10px] bg-ember px-4 text-sm font-semibold text-on-ember transition-colors hover:bg-ember-strong">
            {cta.label}
          </Link>
        </div>

        <button
          type="button"
          className="grid size-11 place-items-center rounded-[10px] text-text lg:hidden"
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
          aria-controls="mobile-menu"
          onClick={() => setOpen((v) => !v)}
        >
          {open ? <X size={22} /> : <Menu size={22} />}
        </button>
      </Container>

      <AnimatePresence>
        {open && (
          <motion.div
            id="mobile-menu"
            className="fixed inset-x-0 bottom-0 top-[calc(4rem+env(safe-area-inset-top))] z-40 overflow-y-auto border-t border-line bg-bg lg:hidden"
            initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2 }}
          >
            <Container className="flex min-h-full flex-col py-6 safe-bottom">
              <ul className="flex flex-col">
                {[{ to: '/', label: 'Home' }, ...NAV, { to: '/security', label: 'Security' }, { to: '/faq', label: 'FAQ' }].map((n, i) => (
                  <motion.li key={n.to} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.03 * i }}>
                    <NavLink
                      to={n.to}
                      end={n.to === '/'}
                      className={({ isActive }) => cx('flex items-center justify-between border-b border-line py-4 font-display text-2xl font-semibold',
                        isActive ? 'text-ember' : 'text-text')}
                    >
                      {n.label}
                    </NavLink>
                  </motion.li>
                ))}
              </ul>
              <div className="mt-auto grid gap-3 pt-8 sm:grid-cols-2">
                {!cta.authed && <Link to="/login" className="grid h-12 place-items-center rounded-[12px] border border-line font-medium">Sign in</Link>}
                <Link to={cta.to} className={cx('grid h-12 place-items-center rounded-[12px] bg-ember font-semibold text-on-ember', cta.authed && 'sm:col-span-2')}>{cta.label}</Link>
              </div>
            </Container>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}

function SiteFooter() {
  const cols = [
    ['Product', [['/features', 'Features'], ['/how-it-works', 'How it works'], ['/security', 'Security'], ['/faq', 'FAQ']]],
    ['Project', [['/about', 'About'], ['/creators', 'Our creators'], ['/contact', 'Contact']]],
    ['Legal', [['/privacy', 'Privacy policy'], ['/terms', 'Terms of use']]],
  ];
  return (
    <footer className="border-t border-line bg-surface/40 safe-bottom">
      <Container className="py-14">
        <div className="grid gap-10 md:grid-cols-[1.4fr_repeat(3,1fr)]">
          <div className="max-w-sm">
            <Logo size={30} />
            <p className="mt-4 text-sm leading-relaxed text-muted">
              An AI agent that carries out web tasks in your own Chrome, shows every step, and asks before anything that matters.
            </p>
          </div>
          {cols.map(([title, links]) => (
            <div key={title}>
              <h2 className="font-mono text-[11px] font-medium uppercase tracking-[0.16em] text-faint">{title}</h2>
              <ul className="mt-4 space-y-2.5 text-sm">
                {links.map(([to, label]) => (
                  <li key={to}><Link to={to} className="text-muted transition-colors hover:text-text">{label}</Link></li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="mt-12 flex flex-col gap-3 border-t border-line pt-6 text-xs leading-relaxed text-faint md:flex-row md:items-start md:justify-between">
          <p className="max-w-2xl">
            Created by {CREATORS.map((c) => c.name).join(' and ')}, {INSTITUTION.department}, {INSTITUTION.short}.{' '}
            <span className="text-muted">{GUIDANCE_PHRASE}.</span>
          </p>
          <p className="shrink-0">© {new Date().getFullYear()} Direct Act project</p>
        </div>
      </Container>
    </footer>
  );
}

/** Public website shell: brand intro (first visit), navigation, page, footer. The /app workspace has its own shell. */
export default function SiteLayout() {
  return (
    <div className="flex min-h-dvh flex-col overflow-x-clip">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-ember focus:px-4 focus:py-2 focus:text-on-ember">
        Skip to content
      </a>
      <Intro />
      <Seo />
      <SiteNav />
      <main id="main" className="flex-1">
        <Suspense fallback={<div className="min-h-[70vh]" aria-busy="true" />}>
          <Outlet />
        </Suspense>
      </main>
      <SiteFooter />
    </div>
  );
}
