import { cx } from '../../lib/format.js';

/** Direct Act mark: a forward chevron whose tip is a cursor point, starting from a "live" node. */
export function LogoMark({ size = 32, className = '', title, animated = false }) {
  return (
    <svg
      viewBox="0 0 64 64" width={size} height={size} className={cx('shrink-0', animated && 'logo-animated', className)}
      role={title ? 'img' : undefined} aria-label={title} aria-hidden={title ? undefined : true}
    >
      <rect width="64" height="64" rx="16" className="fill-text dark:fill-raised" />
      <path d="M19 18h14.5L48 32 33.5 46H19l14.5-14z" className="logo-chevron fill-ember" />
      {animated && <circle cx="48" cy="32" r="10" className="logo-ring fill-none stroke-ember" strokeWidth="2" />}
      <circle cx="19" cy="32" r="4.5" className="logo-node fill-signal" />
    </svg>
  );
}

export function Wordmark({ className = '' }) {
  return (
    <span className={cx('font-display font-semibold tracking-[-0.03em] leading-none', className)}>
      direct<span className="text-ember">·</span>act
    </span>
  );
}

export function Logo({ size = 30, className = '', showWord = true }) {
  return (
    <span className={cx('inline-flex items-center gap-2.5', className)}>
      <LogoMark size={size} />
      {showWord && <Wordmark className="text-[1.2rem]" />}
    </span>
  );
}
