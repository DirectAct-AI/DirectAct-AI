import { Fragment, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { motion, useReducedMotion } from 'motion/react';
import { ArrowRight } from 'lucide-react';
import { useAuth } from '../store/auth.js';
import { cx } from '../lib/format.js';

/** One easing curve and a small set of durations for the whole public site (see site2049.css). */
export const ease = [0.22, 1, 0.36, 1];
export const DUR = { fast: 0.16, base: 0.32, slow: 0.7, cinematic: 1.2 };

export function Container({ className = '', children, as: Tag = 'div', ...rest }) {
  return <Tag {...rest} className={cx('mx-auto w-full max-w-[1240px] px-5 sm:px-8 lg:px-10', className)}>{children}</Tag>;
}

/** Fade-and-rise when scrolled into view, once. Reduced motion shows it in place. */
export function Reveal({ children, delay = 0, className = '', as = 'div', y = 22, ...rest }) {
  const M = motion[as];
  return (
    <M
      {...rest}
      className={className}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '0px 0px -70px 0px' }}
      transition={{ duration: 0.8, ease, delay }}
    >
      {children}
    </M>
  );
}

/**
 * Headline that rises word by word from behind a mask. Screen readers get the plain text once.
 * `animateOnMount` plays immediately (heroes); otherwise it plays when scrolled into view.
 */
const WORD = { hidden: { y: '105%' }, show: { y: '0%' } };

export function SplitText({ text, className = '', delay = 0, stagger = 0.055, animateOnMount = false }) {
  const reduced = useReducedMotion();
  const words = text.split(' ');
  // One trigger per headline (not per word); the words follow through variants.
  const trigger = animateOnMount
    ? { animate: 'show' }
    : { whileInView: 'show', viewport: { once: true, margin: '0px 0px -40px 0px' } };
  return (
    <span className={cx('s49-split', className)}>
      <span className="sr-only">{text}</span>
      <motion.span
        aria-hidden="true"
        initial={reduced ? false : 'hidden'}
        {...trigger}
        transition={{ delayChildren: delay, staggerChildren: stagger }}
      >
        {words.map((w, i) => (
          <Fragment key={i}>
            <span className="s49-word">
              <motion.span variants={WORD} transition={{ duration: 0.9, ease }}>{w}</motion.span>
            </span>
            {i < words.length - 1 && ' '}
          </Fragment>
        ))}
      </motion.span>
    </span>
  );
}

/** Small label above headings: an optional index, a live node and mono caps. */
export function Eyebrow({ children, index, className = '' }) {
  return (
    <p className={cx('s49-kicker', className)}>
      {index && <span className="s49-index">{index}</span>}
      {index && <span className="h-px w-6 bg-line-strong" aria-hidden="true" />}
      {!index && <span className="relative size-1.5 rounded-full bg-signal" aria-hidden="true"><span className="absolute inset-0 animate-ping-soft rounded-full bg-signal" /></span>}
      {children}
    </p>
  );
}

export function SectionHeading({ eyebrow, index, title, lead, align = 'left', className = '' }) {
  return (
    <div className={cx(align === 'center' ? 'mx-auto max-w-3xl text-center' : 'max-w-3xl', className)}>
      {eyebrow && <Reveal><Eyebrow index={index} className={align === 'center' ? 'justify-center' : ''}>{eyebrow}</Eyebrow></Reveal>}
      <h2 className="s49-h2 mt-5 text-balance"><SplitText text={title} delay={0.05} /></h2>
      {lead && <Reveal delay={0.12}><p className="s49-lead mt-5 text-pretty">{lead}</p></Reveal>}
    </div>
  );
}

/** The main call to action always leads to the real app: sign-up, or the workspace when signed in. */
export function usePrimaryCta() {
  const authed = useAuth((s) => s.status === 'authenticated');
  return authed ? { to: '/app', label: 'Open workspace', authed } : { to: '/signup', label: 'Get started', authed };
}

/** Pulls its child a few pixels toward a fine pointer. Touch, keyboard and reduced motion get a still button. */
export function Magnetic({ children, strength = 0.28, className = '' }) {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || !matchMedia('(hover: hover) and (pointer: fine)').matches
      || matchMedia('(prefers-reduced-motion: reduce)').matches) return undefined;
    let raf = 0;
    const move = (e) => {
      const r = el.getBoundingClientRect();
      const x = (e.clientX - (r.left + r.width / 2)) * strength;
      const y = (e.clientY - (r.top + r.height / 2)) * strength;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        el.style.setProperty('--tx', `${x.toFixed(1)}px`);
        el.style.setProperty('--ty', `${y.toFixed(1)}px`);
      });
    };
    const leave = () => { cancelAnimationFrame(raf); el.style.setProperty('--tx', '0px'); el.style.setProperty('--ty', '0px'); };
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerleave', leave);
    return () => { cancelAnimationFrame(raf); el.removeEventListener('pointermove', move); el.removeEventListener('pointerleave', leave); };
  }, [strength]);
  return <span ref={ref} className={cx('s49-magnet', className)}>{children}</span>;
}

export function PrimaryButton({ to, children, className = '', size, magnetic = true }) {
  const btn = (
    <Link to={to} className={cx('s49-btn s49-btn-primary', size === 'sm' && 's49-btn-sm', className)}>
      {children}
      <ArrowRight size={size === 'sm' ? 16 : 18} className="s49-btn-arrow" aria-hidden="true" />
    </Link>
  );
  return magnetic ? <Magnetic className="max-sm:w-full max-sm:*:w-full">{btn}</Magnetic> : btn;
}

export function SecondaryButton({ to, children, className = '', size }) {
  return (
    <Link to={to} className={cx('s49-btn s49-btn-secondary', size === 'sm' && 's49-btn-sm', className)}>
      {children}
    </Link>
  );
}

/** Text link with a drawn underline and arrow. */
export function ArrowLink({ to, children, className = '' }) {
  return (
    <Link to={to} className={cx('s49-link', className)}>
      {children} <ArrowRight size={15} aria-hidden="true" />
    </Link>
  );
}

/** Top of every inner page: atmospheric light, a glide grid and a word-by-word headline. */
export function PageHero({ eyebrow, title, lead, children }) {
  return (
    <section className="relative isolate overflow-hidden">
      <div className="s49-backdrop" aria-hidden="true">
        <div className="s49-aurora s49-aurora-a opacity-40" />
        <div className="s49-aurora s49-aurora-b opacity-40" />
        <div className="s49-horizon !h-[70%] opacity-60"><div className="s49-horizon-glow !top-[30%]" /></div>
        <div className="s49-vignette" />
      </div>
      <Container className="pb-16 pt-16 md:pb-24 md:pt-24 lg:pt-28">
        {eyebrow && (
          <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease }}>
            <Eyebrow>{eyebrow}</Eyebrow>
          </motion.div>
        )}
        <h1 className="s49-h1 mt-6 max-w-5xl text-balance"><SplitText text={title} animateOnMount delay={0.08} /></h1>
        {lead && (
          <motion.p
            className="s49-lead mt-7 max-w-2xl text-pretty"
            initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8, ease, delay: 0.35 }}
          >
            {lead}
          </motion.p>
        )}
        {children}
      </Container>
      <hr className="s49-hairline" />
    </section>
  );
}

export function CtaBand({ title = 'Ready when you are.', lead = 'Create an account, connect your Chrome, and give Direct Act its first instruction.', action }) {
  const primary = usePrimaryCta();
  const cta = action ? { ...action, authed: true } : primary;
  return (
    <section>
      <Container className="py-20 md:py-28">
        <Reveal className="s49-glass relative isolate overflow-hidden !rounded-[32px] px-6 py-14 text-center sm:px-12 md:py-24">
          <div className="s49-backdrop" aria-hidden="true">
            <div className="s49-aurora s49-aurora-a !left-[-30%] !top-[-60%] opacity-50" />
            <div className="s49-aurora s49-aurora-b !right-[-30%] !top-[-40%] opacity-40" />
            <div className="s49-horizon !h-[75%] opacity-70"><div className="s49-horizon-glow !top-[28%]" /></div>
          </div>
          <h2 className="s49-h2 mx-auto max-w-3xl text-balance"><SplitText text={title} /></h2>
          <p className="s49-lead mx-auto mt-5 max-w-xl">{lead}</p>
          <div className="mt-10 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <PrimaryButton to={cta.to}>{cta.label}</PrimaryButton>
            {!cta.authed && <SecondaryButton to="/login">Sign in</SecondaryButton>}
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
