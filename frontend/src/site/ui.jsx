import { Link } from 'react-router-dom';
import { motion } from 'motion/react';
import { ArrowRight } from 'lucide-react';
import { useAuth } from '../store/auth.js';
import { cx } from '../lib/format.js';

export const ease = [0.22, 1, 0.36, 1];

export function Container({ className = '', children, as: Tag = 'div', ...rest }) {
  return <Tag {...rest} className={cx('mx-auto w-full max-w-[1200px] px-5 sm:px-8 lg:px-10', className)}>{children}</Tag>;
}

/** Fade-and-rise when scrolled into view (instant with reduced motion via MotionConfig). */
export function Reveal({ children, delay = 0, className = '', as = 'div', y = 18 }) {
  const M = motion[as];
  return (
    <M
      className={className}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-60px' }}
      transition={{ duration: 0.6, ease, delay }}
    >
      {children}
    </M>
  );
}

/** Small label above headings: a live node + mono caps. The node is the brand's "signal". */
export function Eyebrow({ children, className = '' }) {
  return (
    <p className={cx('inline-flex items-center gap-2 font-mono text-[11px] font-medium uppercase tracking-[0.16em] text-muted', className)}>
      <span className="size-1.5 rounded-full bg-signal" aria-hidden="true" />
      {children}
    </p>
  );
}

export function SectionHeading({ eyebrow, title, lead, align = 'left', className = '' }) {
  return (
    <div className={cx(align === 'center' ? 'mx-auto max-w-3xl text-center' : 'max-w-3xl', className)}>
      {eyebrow && <Reveal><Eyebrow>{eyebrow}</Eyebrow></Reveal>}
      <Reveal delay={0.04}><h2 className="mt-4 text-fluid-h1 font-semibold text-balance">{title}</h2></Reveal>
      {lead && <Reveal delay={0.08}><p className="mt-4 text-[1.05rem] leading-relaxed text-muted text-pretty">{lead}</p></Reveal>}
    </div>
  );
}

/** The main call to action always leads to the real app: sign-up, or the workspace when signed in. */
export function usePrimaryCta() {
  const authed = useAuth((s) => s.status === 'authenticated');
  return authed ? { to: '/app', label: 'Open workspace', authed } : { to: '/signup', label: 'Get started', authed };
}

export function PrimaryButton({ to, children, className = '' }) {
  return (
    <Link
      to={to}
      className={cx(
        'group inline-flex h-12 items-center justify-center gap-2 rounded-[12px] bg-ember px-6 font-semibold text-on-ember',
        'shadow-[0_14px_36px_-16px_var(--ember)] transition-[transform,background-color] duration-200 hover:bg-ember-strong active:scale-[0.98]',
        className,
      )}
    >
      {children}
      <ArrowRight size={18} className="transition-transform duration-200 group-hover:translate-x-0.5" />
    </Link>
  );
}

export function SecondaryButton({ to, children, className = '' }) {
  return (
    <Link
      to={to}
      className={cx('inline-flex h-12 items-center justify-center rounded-[12px] border border-line px-6 font-medium transition-colors hover:border-line-strong hover:bg-surface', className)}
    >
      {children}
    </Link>
  );
}

/** Top of every inner page. */
export function PageHero({ eyebrow, title, lead, children }) {
  return (
    <section className="relative overflow-hidden border-b border-line">
      <div className="grid-texture pointer-events-none absolute inset-0 -z-10" aria-hidden="true" />
      <div className="ember-bloom pointer-events-none absolute -top-40 right-[-10%] -z-10 size-[520px]" aria-hidden="true" />
      <Container className="pb-14 pt-14 md:pb-20 md:pt-20">
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.55, ease }}>
          {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
          <h1 className="mt-5 max-w-4xl text-fluid-hero font-semibold text-balance">{title}</h1>
          {lead && <p className="mt-5 max-w-2xl text-[1.05rem] leading-relaxed text-muted text-pretty sm:text-lg">{lead}</p>}
          {children}
        </motion.div>
      </Container>
    </section>
  );
}

export function CtaBand({ title = 'Ready when you are.', lead = 'Create an account, connect your Chrome, and give Direct Act its first instruction.', action }) {
  const primary = usePrimaryCta();
  const cta = action ? { ...action, authed: true } : primary;
  return (
    <section className="border-t border-line">
      <Container className="py-16 md:py-24">
        <Reveal className="relative overflow-hidden rounded-[22px] border border-line bg-surface p-8 md:p-12">
          <div className="ember-bloom pointer-events-none absolute -right-24 -top-24 size-[380px]" aria-hidden="true" />
          <div className="relative flex flex-col gap-6 md:flex-row md:items-center md:justify-between">
            <div className="max-w-xl">
              <h2 className="font-display text-fluid-h1 font-semibold">{title}</h2>
              <p className="mt-3 text-muted">{lead}</p>
            </div>
            <div className="flex flex-col gap-3 sm:flex-row">
              <PrimaryButton to={cta.to}>{cta.label}</PrimaryButton>
              {!cta.authed && <SecondaryButton to="/login">Sign in</SecondaryButton>}
            </div>
          </div>
        </Reveal>
      </Container>
    </section>
  );
}

/** Long-form text pages (privacy, terms). */
export function Prose({ children }) {
  return <div className="prose-site">{children}</div>;
}
