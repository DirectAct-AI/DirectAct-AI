import { useEffect, useRef, useState } from 'react';
import { useInView } from 'motion/react';
import { BrainCircuit, CheckCheck, Flag, ListChecks, MessageSquareText, MousePointerClick, ScanSearch } from 'lucide-react';
import { cx } from '../lib/format.js';

export const FLOW_STAGES = [
  { key: 'instruction', icon: MessageSquareText, title: 'Your instruction', short: 'You type or say what you need.',
    body: 'Type it, or press the microphone and say it. Plain language is enough: “Find the cheapest train to Mumbai next Friday”.',
    example: '“Download my latest invoice from the billing page.”' },
  { key: 'understanding', icon: BrainCircuit, title: 'Understanding', short: 'It works out the goal and what is missing.',
    body: 'Direct Act works out what a finished task looks like. If something it needs is missing or the request is ambiguous, it asks you first instead of guessing.',
    example: 'Goal: the newest invoice is downloaded. Missing: nothing.' },
  { key: 'planning', icon: ListChecks, title: 'Planning', short: 'It decides the next step, not a fixed script.',
    body: 'It chooses one step at a time from a fixed set of browser actions, based on the goal and what has happened so far. The plan changes when the page does.',
    example: 'Next step: open the billing page.' },
  { key: 'inspection', icon: ScanSearch, title: 'Page inspection', short: 'It reads the live page: links, buttons, fields.',
    body: 'Before each action it reads the page as it is right now: headings, text, links, buttons and form fields. Password and card fields are never read back.',
    example: 'Found: “Invoices” table, first row dated this month, a “Download” link.' },
  { key: 'execution', icon: MousePointerClick, title: 'Action', short: 'It acts in your Chrome tab.',
    body: 'It clicks, types, selects, scrolls or switches tabs in the task tab. Anything consequential, like paying, sending or deleting, waits for your Approve.',
    example: 'Click “Download” on the newest invoice.' },
  { key: 'verification', icon: CheckCheck, title: 'Verification', short: 'It checks the page actually changed.',
    body: 'After acting it looks again to confirm the step worked. If it cannot confirm the result, it tries another way or tells you plainly.',
    example: 'Confirmed: the file was saved to this task’s files.' },
  { key: 'completion', icon: Flag, title: 'Done, and remembered', short: 'You get the result and a record of it.',
    body: 'You get the answer or the finished task, with what was verified and what was not. The task is saved to your private history, where you can continue or delete it.',
    example: 'Result: invoice saved. Remembered in History.' },
];

/** Plays the stages one after another while visible; holds still with reduced motion. */
export function useStageCycle(count, ms = 1300) {
  const ref = useRef(null);
  const inView = useInView(ref, { margin: '-80px' });
  const reduced = typeof window !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  const [active, setActive] = useState(reduced ? count - 1 : 0);
  useEffect(() => {
    if (reduced || !inView) return undefined;
    const t = setInterval(() => setActive((a) => (a + 1) % (count + 1)), ms);
    return () => clearInterval(t);
  }, [inView, reduced, count, ms]);
  return { ref, active: Math.min(active, count - 1), reduced };
}

/** Compact seven-stage strip: horizontal on large screens, vertical below. */
export function FlowStrip() {
  const { ref, active } = useStageCycle(FLOW_STAGES.length);
  return (
    <div ref={ref} className="relative" role="list" aria-label="How a task moves through Direct Act">
      {/* connecting line (desktop) */}
      <div className="absolute left-[7%] right-[7%] top-6 hidden h-0.5 rounded bg-line lg:block" aria-hidden="true">
        <div
          className="h-full rounded bg-gradient-to-r from-ember to-signal transition-[width] duration-700 ease-out"
          style={{ width: `${(active / (FLOW_STAGES.length - 1)) * 100}%` }}
        />
      </div>
      {/* connecting line (mobile) */}
      <div className="absolute bottom-6 left-6 top-6 w-0.5 -translate-x-1/2 rounded bg-line lg:hidden" aria-hidden="true">
        <div
          className="w-full rounded bg-gradient-to-b from-ember to-signal transition-[height] duration-700 ease-out"
          style={{ height: `${(active / (FLOW_STAGES.length - 1)) * 100}%` }}
        />
      </div>
      <ol className="relative grid gap-6 lg:grid-cols-7 lg:gap-3">
        {FLOW_STAGES.map((s, i) => {
          const state = i < active ? 'done' : i === active ? 'active' : 'idle';
          return (
            <li key={s.key} className="flex gap-4 lg:flex-col lg:items-center lg:text-center" role="listitem">
              <span className={cx(
                'relative z-10 grid size-12 shrink-0 place-items-center rounded-full border-2 bg-bg transition-[border-color,color,box-shadow] duration-500',
                state === 'done' && 'border-signal text-signal',
                state === 'active' && 'border-ember text-ember shadow-[0_0_0_6px_var(--ember-soft)]',
                state === 'idle' && 'border-line-strong text-faint',
              )}>
                <s.icon size={19} aria-hidden="true" />
              </span>
              <div className="pt-1 lg:pt-3">
                <p className="font-mono text-[10.5px] text-faint">0{i + 1}</p>
                <h3 className={cx('mt-0.5 text-[15px] font-semibold transition-colors', state === 'idle' ? 'text-muted' : 'text-text')}>{s.title}</h3>
                <p className="mt-1 text-[13px] leading-snug text-muted lg:mx-auto lg:max-w-[150px]">{s.short}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
