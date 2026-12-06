export function Spinner({ size = 16, className = '' }) {
  return (
    <span
      role="status"
      aria-label="Loading"
      className={'inline-block animate-spin-slow rounded-full border-2 border-current border-r-transparent ' + className}
      style={{ width: size, height: size }}
    />
  );
}
