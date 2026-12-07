import { Suspense, useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { AnimatePresence, motion, useScroll, useSpring } from 'motion/react';
import { ArrowUpRight, Menu, X } from 'lucide-react';
import { Logo } from '../components/brand/Logo.jsx';
import { cx } from '../lib/format.js';
import { CREATORS, GUIDANCE_PHRASE, INSTITUTION, SITE } from './content.js';
import Intro from './Intro.jsx';
import Seo from './Seo.jsx';
import { Container, PrimaryButton, ease, usePrimaryCta } from './ui.jsx';
import './site2049.css';

const NAV = [
  { to: '/features', label: 'Features' },
  { to: '/how-it-works', label: 'How it works' },
  { to: '/about', label: 'About' },
  { to: '/creators', label: 'Our creators' },
  { to: '/contact', label: 'Contact' },
];
const MOBILE_NAV = [{ to: '/', label: 'Home' }, ...NAV, { to: '/security', label: 'Security' }, { to: '/faq', label: 'FAQ' }];

function ScrollProgress() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, { stiffness: 220, damping: 40, mass: 0.3 });
  return (
    <motion.div
      aria-hidden="true"
      className="pointer-events-none absolute inset-x-6 bottom-0 h-px origin-left bg-gradient-to-r from-ember via-[#ffb38a] to-[var(--ice)] opacity-70"
      style={{ scaleX }}
    />
  );
}

function SiteNav() {
  const cta = usePrimaryCta();
  const [open, setOpen] = useState(false);
  const [floating, setFloating] = useState(false);
  const { pathname } = useLocation();

  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => {
    const on = () => setFloating(window.scrollY > 24);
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

  return (
    <header className="fixed inset-x-0 top-0 z-50 safe-top">
      <div className="px-3 sm:px-5">
        <div
          data-floating={floating || open}
          className={cx(
            's49-nav-shell relative mx-auto border border-transparent',
            floating || open ? 'mt-3 max-w-[1160px] rounded-full' : 'mt-0 max-w-[1240px] rounded-none',
          )}
        >
          <nav className="flex h-16 items-center justify-between gap-4 pl-4 pr-2 sm:pl-6" aria-label="Main">
            <Link to="/" aria-label="Direct Act home" className="shrink-0 rounded-lg"><Logo size={28} /></Link>

            <div className="hidden items-center gap-0.5 lg:flex">
              {NAV.map((n) => (
                <NavLink
                  key={n.to}
                  to={n.to}
                  className={({ isActive }) => cx(
                    'relative rounded-full px-4 py-2 text-[0.875rem] transition-colors duration-300',
                    isActive ? 'text-text' : 'text-muted hover:text-text',
                  )}
                >
                  {({ isActive }) => (
                    <>
                      {isActive && (
                        <motion.span
                          layoutId="nav-pill"
                          className="absolute inset-0 -z-10 rounded-full bg-white/[0.06] shadow-[inset_0_0_0_1px_var(--line)]"
                          transition={{ type: 'spring', stiffness: 420, damping: 36 }}
                        />
                      )}
                      {n.label}
                      {isActive && <span className="absolute left-1/2 top-1 size-1 -translate-x-1/2 rounded-full bg-ember" aria-hidden="true" />}
                    </>
                  )}
                </NavLink>
              ))}
            </div>

            <div className="hidden items-center gap-1 lg:flex">
              {!cta.authed && <Link to="/login" className="s49-btn s49-btn-ghost s49-btn-sm">Sign in</Link>}
              <PrimaryButton to={cta.to} size="sm" magnetic={false}>{cta.label}</PrimaryButton>
            </div>

            <button
              type="button"
              className="grid size-11 place-items-center rounded-full text-text transition-colors hover:bg-white/5 lg:hidden"
              aria-label={open ? 'Close menu' : 'Open menu'}
              aria-expanded={open}
              aria-controls="mobile-menu"
              onClick={() => setOpen((v) => !v)}
            >
              <AnimatePresence mode="wait" initial={false}>
                <motion.span key={open ? 'x' : 'm'} initial={{ rotate: -90, opacity: 0 }} animate={{ rotate: 0, opacity: 1 }} exit={{ rotate: 90, opacity: 0 }} transition={{ duration: 0.2 }}>
                  {open ? <X size={22} /> : <Menu size={22} />}
                </motion.span>
              </AnimatePresence>
            </button>
          </nav>
          {floating && !open && <ScrollProgress />}
        </div>
      </div>

      <AnimatePresence>
        {open && (
          <motion.div
            id="mobile-menu"
            className="fixed inset-0 -z-10 overflow-y-auto bg-[rgb(5_7_10/0.97)] backdrop-blur-xl lg:hidden"
            initial={{ clipPath: 'circle(0% at calc(100% - 44px) 44px)' }}
            animate={{ clipPath: 'circle(150% at calc(100% - 44px) 44px)' }}
            exit={{ clipPath: 'circle(0% at calc(100% - 44px) 44px)' }}
            transition={{ duration: 0.6, ease }}
          >
            <div className="s49-backdrop" aria-hidden="true"><div className="s49-aurora s49-aurora-a opacity-40" /><div className="s49-aurora s49-aurora-b opacity-30" /></div>
            <Container className="flex min-h-full flex-col pb-8 pt-28 safe-bottom">
              <ul className="flex flex-col">
                {MOBILE_NAV.map((n, i) => (
                  <motion.li key={n.to} initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.12 + 0.04 * i, duration: 0.6, ease }}>
                    <NavLink
                      to={n.to}
                      end={n.to === '/'}
                      className={({ isActive }) => cx('group flex items-baseline gap-4 border-b border-line py-4 font-display text-[2rem] font-semibold tracking-[-0.03em]',
                        isActive ? 'text-ember' : 'text-text')}
                    >
                      <span className="font-mono text-xs font-normal tracking-normal text-faint">0{i + 1}</span>
                      {n.label}
                    </NavLink>
                  </motion.li>
                ))}
              </ul>
              <motion.div className="mt-auto grid gap-3 pt-10 sm:grid-cols-2" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.45 }}>
                {!cta.authed && <Link to="/login" className="s49-btn s49-btn-secondary w-full">Sign in</Link>}
                <Link to={cta.to} className={cx('s49-btn s49-btn-primary w-full', cta.authed && 'sm:col-span-2')}>{cta.label}</Link>
              </motion.div>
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
    <footer className="relative isolate overflow-hidden safe-bottom">
      <hr className="s49-hairline" />
      <div className="s49-backdrop" aria-hidden="true">
        <div className="s49-aurora s49-aurora-c !bottom-[-30vmax] opacity-60" />
      </div>
      <Container className="pt-16 md:pt-20">
        <div className="grid gap-10 md:grid-cols-[1.4fr_repeat(3,1fr)]">
          <div className="max-w-sm">
            <Logo size={28} />
            <p className="s49-kicker mt-6"><span className="size-1.5 rounded-full bg-signal" aria-hidden="true" />{SITE.tagline}</p>
            <p className="mt-4 text-sm leading-relaxed text-muted">
              An AI agent that carries out web tasks in your own Chrome, shows every step, and asks before anything that matters.
            </p>
          </div>
          {cols.map(([title, links]) => (
            <div key={title}>
              <h2 className="font-mono text-[11px] font-medium uppercase tracking-[0.2em] text-faint">{title}</h2>
              <ul className="mt-5 space-y-3 text-sm">
                {links.map(([to, label]) => (
                  <li key={to}>
                    <Link to={to} className="group inline-flex items-center gap-1 text-muted transition-colors hover:text-text">
                      {label}
                      <ArrowUpRight size={13} className="-translate-x-1 opacity-0 transition-all duration-300 group-hover:translate-x-0 group-hover:opacity-100" aria-hidden="true" />
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="mt-14 flex flex-col gap-3 border-t border-line pt-6 text-xs leading-relaxed text-faint md:flex-row md:items-start md:justify-between">
          <p className="max-w-2xl">
            Created by {[...CREATORS].reverse().map((c) => c.name).join(' and ')}, {INSTITUTION.department}, {INSTITUTION.short}.{' '}
            <span className="text-muted">{GUIDANCE_PHRASE}.</span>
          </p>
          <p className="shrink-0">© {new Date().getFullYear()} Direct Act project</p>
        </div>
      </Container>
      <div className="mt-10 overflow-hidden" aria-hidden="true">
        <p className="s49-wordmark -mb-[0.12em] text-center">direct·act</p>
      </div>
    </footer>
  );
}

/** Lights up the card under a fine pointer (see .s49-spot / card rules in site2049.css). */
function useCardSpotlight(ref) {
  useEffect(() => {
    const root = ref.current;
    if (!root || !matchMedia('(hover: hover) and (pointer: fine)').matches) return undefined;
    let raf = 0;
    const onMove = (e) => {
      const card = e.target.closest?.('.s49-spot, .border.bg-surface, .border.bg-bg');
      if (!card) return;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const r = card.getBoundingClientRect();
        card.style.setProperty('--mx', `${e.clientX - r.left}px`);
        card.style.setProperty('--my', `${e.clientY - r.top}px`);
      });
    };
    root.addEventListener('pointermove', onMove, { passive: true });
    return () => { cancelAnimationFrame(raf); root.removeEventListener('pointermove', onMove); };
  }, [ref]);
}

function RouteFallback() {
  return <div className="min-h-[80vh]" aria-busy="true"><div className="s49-route-line" /></div>;
}

/**
 * Public website shell: brand intro (first visit), floating navigation, page, footer.
 * The public site always uses the 2049 dark stage; the /app workspace has its own shell and theme.
 */
export default function SiteLayout() {
  const { pathname } = useLocation();
  const mainRef = useRef(null);
  useCardSpotlight(mainRef);

  return (
    <div data-theme="dark" className="site-2049 relative isolate flex min-h-dvh flex-col overflow-x-clip">
      <div className="site-atmos" aria-hidden="true" />
      <div className="site-grain" aria-hidden="true" />
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-full focus:bg-ember focus:px-4 focus:py-2 focus:text-on-ember">
        Skip to content
      </a>
      <Intro />
      <Seo />
      <SiteNav />
      <main id="main" ref={mainRef} className="flex-1">
        <Suspense fallback={<RouteFallback />}>
          <motion.div key={pathname} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.5, ease }}>
            <Outlet />
          </motion.div>
        </Suspense>
      </main>
      <SiteFooter />
    </div>
  );
}
