import { forwardRef } from 'react';
import { cx } from '../../lib/format.js';
import { Spinner } from './Spinner.jsx';

const VARIANTS = {
  primary: 'bg-ember text-on-ember hover-device:hover:bg-ember-strong shadow-[0_8px_24px_-12px_var(--ember)]',
  secondary: 'bg-raised text-text border border-line hover-device:hover:border-line-strong',
  ghost: 'text-muted hover-device:hover:text-text hover-device:hover:bg-raised',
  danger: 'bg-danger-soft text-danger border border-danger/30 hover-device:hover:bg-danger hover-device:hover:text-white',
  outline: 'border border-line text-text hover-device:hover:border-ember hover-device:hover:text-ember',
};
const SIZES = {
  sm: 'h-9 px-3 text-[13px] gap-1.5 rounded-[9px]',
  md: 'h-11 px-4 text-sm gap-2 rounded-ctl',
  lg: 'h-12 px-5 text-[15px] gap-2 rounded-[12px]',
};

export const Button = forwardRef(function Button(
  { variant = 'secondary', size = 'md', loading = false, className = '', children, disabled, type = 'button', ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      className={cx(
        'inline-flex select-none items-center justify-center whitespace-nowrap font-medium transition-[background,color,border,box-shadow,transform] duration-150 active:scale-[0.98] disabled:opacity-50 disabled:active:scale-100',
        VARIANTS[variant], SIZES[size], className,
      )}
      {...rest}
    >
      {loading && <Spinner size={14} />}
      {children}
    </button>
  );
});

export const IconButton = forwardRef(function IconButton(
  { label, className = '', size = 'md', active = false, children, type = 'button', ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      aria-label={label}
      title={label}
      className={cx(
        'inline-grid shrink-0 place-items-center rounded-ctl text-muted transition-colors duration-150 disabled:opacity-40',
        'hover-device:hover:bg-raised hover-device:hover:text-text',
        active && 'bg-ember-soft text-ember',
        size === 'sm' ? 'size-9' : 'size-11',
        className,
      )}
      {...rest}
    >
      {children}
    </button>
  );
});
