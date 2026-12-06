import { useEffect, useRef } from 'react';
import { Check, MousePointer2 } from 'lucide-react';

/**
 * Lightweight CSS-3D brand visual: three browser "planes" in perspective with the
 * Direct Act trace running through them. Pointer tilt only on fine-pointer devices
 * without reduced motion; otherwise a static composition. No WebGL.
 */
export default function BrandScene() {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!fine || reduced) return undefined;
    let raf = 0;
    const onMove = (e) => {
      const r = el.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        el.style.setProperty('--rx', `${(12 - y * 8).toFixed(2)}deg`);
        el.style.setProperty('--ry', `${(-18 + x * 10).toFixed(2)}deg`);
      });
    };
    const reset = () => { el.style.setProperty('--rx', '12deg'); el.style.setProperty('--ry', '-18deg'); };
    el.addEventListener('pointermove', onMove);
    el.addEventListener('pointerleave', reset);
    return () => { cancelAnimationFrame(raf); el.removeEventListener('pointermove', onMove); el.removeEventListener('pointerleave', reset); };
  }, []);

  const plane = 'absolute inset-0 rounded-[18px] border border-line bg-surface/90 shadow-float backdrop-blur-[2px]';
  return (
    <div
      ref={ref}
      aria-hidden="true"
      className="relative mx-auto aspect-[5/4] w-full max-w-[520px] select-none [perspective:1400px]"
      style={{ '--rx': '12deg', '--ry': '-18deg' }}
    >
      <div
        className="absolute inset-[6%] transition-transform duration-500 ease-out [transform-style:preserve-3d]"
        style={{ transform: 'rotateX(var(--rx)) rotateY(var(--ry))' }}
      >
        {/* back plane */}
        <div className={plane} style={{ transform: 'translateZ(-90px) translateX(9%) translateY(-9%)', opacity: 0.55 }}>
          <PlaneChrome />
          <div className="space-y-2 p-5">
            <div className="h-2.5 w-2/3 rounded bg-raised" />
            <div className="h-2.5 w-1/2 rounded bg-raised" />
          </div>
        </div>
        {/* middle plane */}
        <div className={plane} style={{ transform: 'translateZ(-40px) translateX(4%) translateY(-4%)', opacity: 0.8 }}>
          <PlaneChrome />
          <div className="grid grid-cols-3 gap-2 p-5">
            {[0, 1, 2].map((i) => <div key={i} className="h-14 rounded-lg bg-raised" />)}
          </div>
        </div>
        {/* front plane with the trace */}
        <div className={plane} style={{ transform: 'translateZ(20px)' }}>
          <PlaneChrome url="shop.example/checkout" />
          <div className="relative p-5 sm:p-6">
            <div className="trace space-y-3.5 pl-9">
              {[
                ['Open the store', 'done'],
                ['Find “running shoes, size 42”', 'done'],
                ['Compare three reviews', 'done'],
                ['Place the order?', 'ask'],
              ].map(([label, state]) => (
                <div key={label} className="relative flex items-center gap-3">
                  <span
                    className={
                      'absolute -left-9 grid size-6 place-items-center rounded-full border-2 ' +
                      (state === 'done' ? 'border-signal bg-signal-soft text-signal' : 'border-amber bg-amber-soft text-amber')
                    }
                  >
                    {state === 'done' ? <Check size={12} strokeWidth={3} /> : <span className="size-1.5 rounded-full bg-amber" />}
                  </span>
                  <span className={'text-[13px] sm:text-sm ' + (state === 'ask' ? 'font-semibold text-text' : 'text-muted')}>{label}</span>
                </div>
              ))}
            </div>
            <div className="mt-5 flex flex-wrap gap-2 pl-9">
              <span className="rounded-full bg-ember px-3 py-1 text-xs font-semibold text-on-ember">Approve</span>
              <span className="rounded-full border border-line px-3 py-1 text-xs text-muted">Not now</span>
            </div>
          </div>
          <MousePointer2 className="absolute bottom-[14%] right-[16%] size-6 fill-ember text-ember drop-shadow" />
        </div>
      </div>
    </div>
  );
}

function PlaneChrome({ url = '' }) {
  return (
    <div className="flex items-center gap-2 border-b border-line px-4 py-2.5">
      <span className="size-2 rounded-full bg-line-strong" />
      <span className="size-2 rounded-full bg-line-strong" />
      <span className="size-2 rounded-full bg-line-strong" />
      {url && <span className="ml-2 truncate rounded-md bg-raised px-2 py-0.5 font-mono text-[10px] text-muted">{url}</span>}
    </div>
  );
}
