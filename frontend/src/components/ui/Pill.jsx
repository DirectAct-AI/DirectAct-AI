import { cx } from '../../lib/format.js';

const TONES = {
  ok: 'text-signal bg-signal-soft border-signal/25',
  live: 'text-ember bg-ember-soft border-ember/25',
  wait: 'text-amber bg-amber-soft border-amber/30',
  bad: 'text-danger bg-danger-soft border-danger/25',
  muted: 'text-muted bg-raised border-line',
  idle: 'text-muted bg-raised border-line',
};

export function Pill({ tone = 'muted', dot = false, className = '', children }) {
  return (
    <span className={cx('inline-flex max-w-full items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11.5px] font-medium', TONES[tone], className)}>
      {dot && <span className={cx('size-1.5 shrink-0 rounded-full bg-current', (tone === 'live' || tone === 'wait') && 'animate-breathe')} />}
      <span className="truncate">{children}</span>
    </span>
  );
}
