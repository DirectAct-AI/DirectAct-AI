import { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';

const KEY = 'directact_intro_seen';
const TOTAL_MS = 1750;

function shouldPlay() {
  try {
    if (sessionStorage.getItem(KEY)) return false;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
    return true;
  } catch {
    return false;
  }
}

function markSeen() {
  try { sessionStorage.setItem(KEY, '1'); } catch { /* storage unavailable */ }
}

const ease = [0.22, 1, 0.36, 1];
const WORD = ['d', 'i', 'r', 'e', 'c', 't', '·', 'a', 'c', 't'];

/**
 * "Signal → Act": the Direct Act signature intro. A live node lights up, the ember chevron is
 * drawn forward from it like an action being carried out, a click ripple lands on its tip, the
 * wordmark rises, and the curtain lifts. About 1.75 s, first visit per browser session only,
 * skippable (button, click, Esc, any key), silent, and never shown with reduced motion.
 */
export default function Intro() {
  const [show, setShow] = useState(shouldPlay);

  useEffect(() => {
    if (!show) return undefined;
    markSeen();
    const done = () => setShow(false);
    const t = setTimeout(done, TOTAL_MS);
    const onKey = () => done();
    window.addEventListener('keydown', onKey);
    return () => { clearTimeout(t); window.removeEventListener('keydown', onKey); };
  }, [show]);

  return (
    <AnimatePresence>
      {show && (
        <motion.div
          key="intro"
          className="fixed inset-0 z-[100] grid place-items-center bg-[#07090d] text-[#eceff3]"
          initial={{ opacity: 1 }}
          exit={{ opacity: 0, clipPath: 'inset(0 0 100% 0)' }}
          transition={{ duration: 0.55, ease }}
          onClick={() => setShow(false)}
          data-testid="brand-intro"
        >
          {/* soft ember bloom that follows the act */}
          <motion.div
            aria-hidden="true"
            className="pointer-events-none absolute size-[60vmin] rounded-full"
            style={{ background: 'radial-gradient(circle, rgb(255 91 31 / 0.22), transparent 65%)' }}
            initial={{ opacity: 0, scale: 0.6, x: '-12%' }}
            animate={{ opacity: 1, scale: 1, x: '0%' }}
            transition={{ duration: 1.1, ease }}
          />

          <div className="relative flex flex-col items-center" aria-hidden="true">
            <svg viewBox="0 0 64 64" className="size-24 sm:size-28">
              <motion.rect
                width="64" height="64" rx="16" fill="#161c25"
                initial={{ scale: 0.82, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                transition={{ duration: 0.4, ease }} style={{ transformOrigin: '32px 32px' }}
              />
              <motion.path
                d="M19 18h14.5L48 32 33.5 46H19l14.5-14z" fill="#ff5b1f"
                initial={{ clipPath: 'inset(0 100% 0 0)' }} animate={{ clipPath: 'inset(0 0% 0 0)' }}
                transition={{ delay: 0.32, duration: 0.42, ease }}
              />
              <motion.circle
                cx="19" cy="32" r="4.5" fill="#22c7b2"
                initial={{ scale: 0 }} animate={{ scale: [0, 1.5, 1] }}
                transition={{ delay: 0.12, duration: 0.4, ease }} style={{ transformOrigin: '19px 32px' }}
              />
              {/* click ripple on the chevron tip */}
              <motion.circle
                cx="48" cy="32" r="6" fill="none" stroke="#ff7a45" strokeWidth="1.5"
                initial={{ scale: 0.2, opacity: 0 }} animate={{ scale: 2.4, opacity: [0, 0.9, 0] }}
                transition={{ delay: 0.72, duration: 0.5, ease: 'easeOut' }} style={{ transformOrigin: '48px 32px' }}
              />
            </svg>

            <div className="mt-6 flex overflow-hidden font-display text-4xl font-semibold tracking-[-0.03em] sm:text-5xl">
              {WORD.map((ch, i) => (
                <motion.span
                  key={i}
                  className={ch === '·' ? 'text-[#ff5b1f]' : ''}
                  initial={{ y: '110%' }} animate={{ y: '0%' }}
                  transition={{ delay: 0.62 + i * 0.035, duration: 0.45, ease }}
                >
                  {ch}
                </motion.span>
              ))}
            </div>
            <motion.p
              className="mt-3 text-sm tracking-[0.18em] text-[#8f99a8] uppercase"
              initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 1.0, duration: 0.4, ease }}
            >
              Say it. Watch it happen.
            </motion.p>
          </div>

          <button
            type="button"
            onClick={(e) => { e.stopPropagation(); setShow(false); }}
            className="absolute bottom-[max(1.5rem,env(safe-area-inset-bottom))] right-5 rounded-full border border-white/15 px-4 py-2 text-xs font-medium text-[#c7ced8] hover:border-white/35 hover:text-white"
          >
            Skip intro
          </button>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
