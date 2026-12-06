import { useEffect, useId } from 'react';
import { createPortal } from 'react-dom';
import { AnimatePresence, motion } from 'motion/react';
import { X } from 'lucide-react';
import { IconButton } from './Button.jsx';

/** Side panel (right/left) that becomes a bottom sheet on phones. */
export function Sheet({ open, onClose, title, side = 'right', children }) {
  const id = useId();
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  const fromX = side === 'left' ? '-100%' : '100%';
  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[70]">
          <motion.div className="absolute inset-0 bg-black/50" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} />
          {/* phones: bottom sheet */}
          <motion.div role="dialog" aria-modal="true" aria-labelledby={id}
            initial={{ y: '100%' }} animate={{ y: 0 }} exit={{ y: '100%' }} transition={{ type: 'tween', duration: 0.24, ease: 'easeOut' }}
            className="absolute inset-x-0 bottom-0 flex max-h-[88dvh] flex-col rounded-t-[22px] border-t border-line bg-overlay shadow-float safe-bottom sm:hidden">
            <div className="mx-auto mt-2.5 h-1 w-10 rounded-full bg-line-strong" aria-hidden="true" />
            <Header id={id} title={title} onClose={onClose} />
            <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">{children}</div>
          </motion.div>
          {/* tablets+: side panel */}
          <motion.div role="dialog" aria-modal="true" aria-labelledby={`${id}-s`}
            initial={{ x: fromX }} animate={{ x: 0 }} exit={{ x: fromX }} transition={{ type: 'tween', duration: 0.24, ease: 'easeOut' }}
            className={'absolute inset-y-0 hidden w-[min(420px,88vw)] flex-col border-line bg-overlay shadow-float sm:flex ' + (side === 'left' ? 'left-0 border-r' : 'right-0 border-l')}>
            <Header id={`${id}-s`} title={title} onClose={onClose} />
            <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-6">{children}</div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  );
}

function Header({ id, title, onClose }) {
  return (
    <div className="flex items-center gap-2 px-4 py-3">
      <h2 id={id} className="flex-1 font-sans text-base font-semibold">{title}</h2>
      <IconButton label="Close" size="sm" onClick={onClose}><X size={18} /></IconButton>
    </div>
  );
}
