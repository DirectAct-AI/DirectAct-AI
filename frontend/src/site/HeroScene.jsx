import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { Check, Lock, MousePointer2, Mic } from 'lucide-react';

/**
 * Homepage hero visual: an instruction becomes a live trace of browser steps inside a Chrome-like
 * window, ending at the moment Direct Act stops to ask. CSS 3D planes (no WebGL), pointer tilt only
 * on fine pointers, steps play once per cycle; with reduced motion the finished state is shown still.
 */
const STEPS = [
  { label: 'Open the store in a new tab', url: 'shop.example' },
  { label: 'Search “running shoes, size 42”', url: 'shop.example/search?q=running+shoes' },
  { label: 'Compare three reviews', url: 'shop.example/p/trail-runner/reviews' },
  { label: 'Add the best-rated pair to the cart', url: 'shop.example/cart' },
];
const ASK = { label: 'Place the order?', url: 'shop.example/checkout' };

export default function HeroScene() {
  const ref = useRef(null);
  const reduced = typeof window !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  const [step, setStep] = useState(reduced ? STEPS.length + 1 : 0);

  // Step through the trace, hold on the question, then start again.
  useEffect(() => {
    if (reduced) return undefined;
    const delay = step === 0 ? 900 : step <= STEPS.length ? 1050 : 3600;
    const t = setTimeout(() => setStep((s) => (s > STEPS.length ? 0 : s + 1)), delay);
    return () => clearTimeout(t);
  }, [step, reduced]);

  useEffect(() => {
    const el = ref.current;
    if (!el || reduced || !matchMedia('(hover: hover) and (pointer: fine)').matches) return undefined;
    let raf = 0;
    const onMove = (e) => {
      const r = el.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        el.style.setProperty('--rx', `${(8 - y * 6).toFixed(2)}deg`);
        el.style.setProperty('--ry', `${(-14 + x * 8).toFixed(2)}deg`);
      });
    };
    const reset = () => { el.style.setProperty('--rx', '8deg'); el.style.setProperty('--ry', '-14deg'); };
    el.addEventListener('pointermove', onMove);
    el.addEventListener('pointerleave', reset);
    return () => { cancelAnimationFrame(raf); el.removeEventListener('pointermove', onMove); el.removeEventListener('pointerleave', reset); };
  }, [reduced]);

  const done = Math.min(step, STEPS.length);
  const asking = step > STEPS.length;
  const url = asking ? ASK.url : (STEPS[Math.max(0, step - 1)]?.url ?? 'about:blank');

  const plane = 'absolute inset-0 rounded-[18px] border border-line bg-surface shadow-float';
  return (
    <div
      ref={ref}
      aria-hidden="true"
      className="relative mx-auto aspect-[10/9] w-full max-w-[560px] select-none [perspective:1600px]"
      style={{ '--rx': '8deg', '--ry': '-14deg' }}
    >
      <div className="ember-bloom absolute inset-[8%] blur-2xl" />
      <div
        className="absolute inset-[5%] transition-transform duration-700 ease-out [transform-style:preserve-3d] max-md:![transform:none]"
        style={{ transform: 'rotateX(var(--rx)) rotateY(var(--ry))' }}
      >
        {/* tabs behind: the person's other tabs stay untouched */}
        <div className={plane + ' opacity-40'} style={{ transform: 'translateZ(-110px) translate(9%, -10%)' }}>
          <Chrome url="your-other-tab.example" />
        </div>
        <div className={plane + ' opacity-70'} style={{ transform: 'translateZ(-55px) translate(4.5%, -5%)' }}>
          <Chrome url="direct-act / workspace" />
        </div>

        {/* task tab */}
        <div className={plane + ' overflow-hidden'} style={{ transform: 'translateZ(10px)' }}>
          <Chrome url={url} live />
          <div className="relative p-5 sm:p-6">
            <div className="flex items-start gap-2.5 rounded-[12px] border border-line bg-raised/70 px-3.5 py-3 text-[13px] leading-snug sm:text-sm">
              <Mic size={15} className="mt-0.5 shrink-0 text-ember" />
              <span className="text-text">Find well-reviewed running shoes in size 42 and order the best pair.</span>
            </div>

            <ol className="trace mt-5 space-y-3 pl-9">
              {STEPS.map((s, i) => {
                const state = i < done ? 'done' : i === done && !asking ? 'active' : 'idle';
                return (
                  <li key={s.label} className="relative flex min-h-6 items-center">
                    <Node state={state} />
                    <span className={'text-[13px] transition-colors duration-300 sm:text-sm ' + (state === 'idle' ? 'text-faint' : state === 'active' ? 'text-text' : 'text-muted')}>
                      {s.label}
                    </span>
                  </li>
                );
              })}
              <li className="relative flex min-h-6 items-center">
                <Node state={asking ? 'ask' : 'idle'} />
                <span className={'text-[13px] font-semibold sm:text-sm ' + (asking ? 'text-text' : 'text-faint')}>{ASK.label}</span>
              </li>
            </ol>

            <AnimatePresence>
              {asking && (
                <motion.div
                  initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                  transition={{ duration: 0.35 }}
                  className="mt-4 flex flex-wrap items-center gap-2 pl-9"
                >
                  <span className="rounded-full bg-ember px-3 py-1 text-xs font-semibold text-on-ember">Approve</span>
                  <span className="rounded-full border border-line px-3 py-1 text-xs text-muted">Not now</span>
                  <span className="ml-auto rounded-full bg-amber-soft px-2.5 py-1 font-mono text-[11px] text-amber">1:58</span>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          <motion.div
            className="absolute"
            animate={{ left: asking ? '30%' : `${62 - done * 6}%`, top: asking ? '86%' : `${46 + done * 9}%` }}
            transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
          >
            <MousePointer2 className="size-6 fill-ember text-ember drop-shadow-[0_4px_10px_rgb(0_0_0/0.35)]" />
          </motion.div>
        </div>
      </div>
    </div>
  );
}

function Node({ state }) {
  const cls = {
    done: 'border-signal bg-signal-soft text-signal',
    active: 'border-ember bg-ember-soft',
    ask: 'border-amber bg-amber-soft',
    idle: 'border-line-strong bg-surface',
  }[state];
  return (
    <span className={'absolute -left-9 grid size-6 place-items-center rounded-full border-2 transition-colors duration-300 ' + cls}>
      {state === 'done' && <Check size={12} strokeWidth={3} />}
      {state === 'active' && <span className="relative size-1.5 rounded-full bg-ember"><span className="absolute inset-0 animate-ping-soft rounded-full bg-ember" /></span>}
      {state === 'ask' && <span className="relative size-1.5 rounded-full bg-amber"><span className="absolute inset-0 animate-ping-soft rounded-full bg-amber" /></span>}
    </span>
  );
}

function Chrome({ url = '', live = false }) {
  return (
    <div className="flex items-center gap-2 border-b border-line px-4 py-2.5">
      <span className="size-2 rounded-full bg-line-strong" />
      <span className="size-2 rounded-full bg-line-strong" />
      <span className="size-2 rounded-full bg-line-strong" />
      <span className="ml-2 flex min-w-0 flex-1 items-center gap-1.5 truncate rounded-md bg-raised px-2 py-0.5 font-mono text-[10px] text-muted">
        <Lock size={9} className="shrink-0" />
        <span className="truncate">{url}</span>
      </span>
      {live && <span className="flex shrink-0 items-center gap-1 font-mono text-[10px] text-signal"><span className="size-1.5 animate-breathe rounded-full bg-signal" />live</span>}
    </div>
  );
}
