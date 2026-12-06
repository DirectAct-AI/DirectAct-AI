import { lazy, Suspense, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'motion/react';
import {
  ArrowRight, BookOpenText, AppWindow, Clock3, FileText, Hand, History, KeyRound, Mic, ShieldCheck, Ban, Menu, X,
} from 'lucide-react';
import { Logo } from '../components/brand/Logo.jsx';
import { useAuth } from '../store/auth.js';

const BrandScene = lazy(() => import('../components/brand/BrandScene.jsx'));

const fade = { initial: { y: 14 }, whileInView: { y: 0 }, viewport: { once: true, margin: '-60px' }, transition: { duration: 0.45, ease: 'easeOut' } };

export default function Landing() {
  const authed = useAuth((s) => s.status === 'authenticated');
  const [menu, setMenu] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on();
    window.addEventListener('scroll', on, { passive: true });
    return () => window.removeEventListener('scroll', on);
  }, []);

  const cta = authed ? { to: '/app', label: 'Open workspace' } : { to: '/signup', label: 'Get started free' };

  return (
    <div className="min-h-dvh overflow-x-clip">
      <header className={'sticky top-0 z-40 safe-top transition-colors ' + (scrolled ? 'border-b border-line bg-bg/85 backdrop-blur-md' : '')}>
        <nav className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8" aria-label="Main">
          <Link to="/" aria-label="Direct Act home"><Logo /></Link>
          <div className="hidden items-center gap-7 text-sm text-muted md:flex">
            <a href="#how" className="hover:text-text">How it works</a>
            <a href="#trust" className="hover:text-text">Trust & control</a>
            <a href="#examples" className="hover:text-text">Examples</a>
          </div>
          <div className="hidden items-center gap-2 md:flex">
            {!authed && <Link to="/login" className="rounded-ctl px-4 py-2 text-sm font-medium text-muted hover:text-text">Sign in</Link>}
            <Link to={cta.to} className="inline-flex h-10 items-center gap-1.5 rounded-ctl bg-ember px-4 text-sm font-semibold text-on-ember">
              {cta.label} <ArrowRight size={16} />
            </Link>
          </div>
          <button className="grid size-11 place-items-center rounded-ctl text-text md:hidden" aria-label={menu ? 'Close menu' : 'Open menu'}
            aria-expanded={menu} onClick={() => setMenu((v) => !v)}>
            {menu ? <X size={22} /> : <Menu size={22} />}
          </button>
        </nav>
        {menu && (
          <div className="border-b border-line bg-bg px-5 pb-5 md:hidden">
            <div className="flex flex-col gap-1 text-[15px]">
              {[['#how', 'How it works'], ['#trust', 'Trust & control'], ['#examples', 'Examples']].map(([h, l]) => (
                <a key={h} href={h} onClick={() => setMenu(false)} className="rounded-ctl px-3 py-3 text-muted hover:bg-raised hover:text-text">{l}</a>
              ))}
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2">
              {!authed && <Link to="/login" className="grid h-11 place-items-center rounded-ctl border border-line text-sm font-medium">Sign in</Link>}
              <Link to={cta.to} className={'grid h-11 place-items-center rounded-ctl bg-ember text-sm font-semibold text-on-ember ' + (authed ? 'col-span-2' : '')}>{cta.label}</Link>
            </div>
          </div>
        )}
      </header>

      <main>
        {/* Hero */}
        <section className="relative">
          <div className="grid-texture pointer-events-none absolute inset-0 -z-10" aria-hidden="true" />
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-16 pt-10 sm:px-8 md:pt-16 lg:grid-cols-[1.05fr_1fr] lg:gap-8 lg:pb-24">
            <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease: 'easeOut' }}>
              <span className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 text-xs text-muted">
                <span className="size-1.5 rounded-full bg-signal" /> AI agent for your own Chrome
              </span>
              <h1 className="mt-5 text-fluid-display font-semibold">
                Say it.<br /><span className="text-ember">Watch it happen.</span>
              </h1>
              <p className="mt-5 max-w-xl text-[1.05rem] leading-relaxed text-muted sm:text-lg">
                Tell Direct Act what you need done on the web — by typing or speaking. It works in your Chrome,
                shows every step as it goes, and stops to ask you before anything that matters.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link to={cta.to} className="inline-flex h-12 items-center justify-center gap-2 rounded-[12px] bg-ember px-6 font-semibold text-on-ember shadow-[0_12px_32px_-14px_var(--ember)]">
                  {cta.label} <ArrowRight size={18} />
                </Link>
                <a href="#how" className="inline-flex h-12 items-center justify-center rounded-[12px] border border-line px-6 font-medium hover:border-line-strong">
                  See how it works
                </a>
              </div>
            </motion.div>
            <Suspense fallback={<div className="mx-auto aspect-[5/4] w-full max-w-[520px] rounded-[22px] border border-line bg-surface" />}>
              <BrandScene />
            </Suspense>
          </div>
        </section>

        {/* How it works — the trace */}
        <section id="how" className="scroll-mt-20 border-t border-line bg-surface/50">
          <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 md:py-24">
            <motion.h2 {...fade} className="text-fluid-h1 font-semibold">One sentence in. A verified result out.</motion.h2>
            <motion.p {...fade} className="mt-3 max-w-2xl text-muted">Every task follows the same visible path, so you always know what happened and why.</motion.p>
            <ol className="mt-12 grid gap-8 md:grid-cols-4 md:gap-5">
              {[
                ['01', 'Say what you need', 'Type or speak in plain language — no scripts, no setup per website.', Mic],
                ['02', 'It works in your Chrome', 'It reads each page, picks the right link or button and acts — using your own signed-in profile.', AppWindow],
                ['03', 'You stay in charge', 'Payments, sending, deleting and sign-ins wait for you. Every question shows a 120-second timer.', Hand],
                ['04', 'Checked, then remembered', 'It verifies the result on the page and keeps a private history you can search, continue or delete.', History],
              ].map(([n, t, d, Icon], i) => (
                <motion.li key={n} {...fade} transition={{ ...fade.transition, delay: i * 0.06 }} className="relative">
                  <div className="flex items-center gap-3">
                    <span className="grid size-10 place-items-center rounded-full border-2 border-ember bg-ember-soft text-ember"><Icon size={18} /></span>
                    <span className="font-mono text-xs text-faint">{n}</span>
                    {i < 3 && <span className="hidden h-0.5 flex-1 rounded bg-gradient-to-r from-ember to-transparent md:block" aria-hidden="true" />}
                  </div>
                  <h3 className="mt-4 text-lg font-semibold">{t}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-muted">{d}</p>
                </motion.li>
              ))}
            </ol>
          </div>
        </section>

        {/* Trust */}
        <section id="trust" className="scroll-mt-20">
          <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 md:py-24">
            <motion.h2 {...fade} className="text-fluid-h1 font-semibold">Powerful, because it’s careful.</motion.h2>
            <div className="mt-10 grid gap-px overflow-hidden rounded-[18px] border border-line bg-line sm:grid-cols-2 lg:grid-cols-3">
              {[
                [ShieldCheck, 'Asks before it acts', 'Buying, sending, posting, deleting or changing settings always needs your approval — one action at a time.'],
                [KeyRound, 'Never touches passwords', 'It never reads, types or stores passwords, card numbers or codes. Chrome’s own password manager fills sign-ins for you.'],
                [Clock3, '120 seconds to answer', 'If you don’t reply in time, only that task stops. Your browser and saved progress stay.'],
                [Ban, 'Never clicks ads', 'Sponsored links and ads are refused. Cookie banners get the most private choice.'],
                [FileText, 'Reads documents', 'PDFs and long pages are read with page references, so answers point to where they came from.'],
                [BookOpenText, 'Your history, your call', 'Only tasks you ask for are remembered, privately per account. Search, continue or delete anytime.'],
              ].map(([Icon, t, d]) => (
                <motion.div key={t} {...fade} className="bg-bg p-6 sm:p-7">
                  <Icon size={20} className="text-ember" />
                  <h3 className="mt-4 font-semibold">{t}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-muted">{d}</p>
                </motion.div>
              ))}
            </div>
          </div>
        </section>

        {/* Examples */}
        <section id="examples" className="scroll-mt-20 border-t border-line bg-surface/50">
          <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 md:py-24">
            <motion.h2 {...fade} className="text-fluid-h1 font-semibold">Things people ask.</motion.h2>
            <div className="mt-8 flex flex-wrap gap-2.5">
              {[
                'Find the cheapest flight to Lisbon next Friday',
                'Read this contract PDF and tell me the notice period',
                'Compare three reviews of the Model X running shoe',
                'Download my latest invoice from the billing page',
                'What did I look up about the library yesterday?',
                'Continue my previous task',
              ].map((t) => (
                <span key={t} className="rounded-full border border-line bg-bg px-4 py-2 text-sm text-muted">“{t}”</span>
              ))}
            </div>
            <div className="mt-12 flex flex-col items-start gap-4 rounded-[22px] border border-line bg-bg p-7 sm:flex-row sm:items-center sm:justify-between md:p-10">
              <div>
                <h3 className="font-display text-2xl font-semibold">Ready when you are.</h3>
                <p className="mt-1 text-muted">Create an account, authorize a Chrome profile, and give your first instruction.</p>
              </div>
              <Link to={cta.to} className="inline-flex h-12 shrink-0 items-center gap-2 rounded-[12px] bg-ember px-6 font-semibold text-on-ember">
                {cta.label} <ArrowRight size={18} />
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line safe-bottom">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-5 py-8 text-sm text-faint sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <Logo size={24} />
          <p>Browser automation that asks first. © {new Date().getFullYear()} Direct Act</p>
        </div>
      </footer>
    </div>
  );
}
