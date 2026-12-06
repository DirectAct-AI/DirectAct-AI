import { create } from 'zustand';
import { AnimatePresence, motion } from 'motion/react';
import { CheckCircle2, AlertTriangle } from 'lucide-react';

const useToasts = create((set) => ({ items: [], set }));
let n = 0;
export function toast(text, tone = 'ok') {
  const id = ++n;
  useToasts.getState().set((s) => ({ items: [...s.items, { id, text, tone }] }));
  setTimeout(() => useToasts.getState().set((s) => ({ items: s.items.filter((t) => t.id !== id) })), 3800);
}

export function ToastHost() {
  const items = useToasts((s) => s.items);
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-[calc(5.5rem+env(safe-area-inset-bottom))] z-[90] flex flex-col items-center gap-2 px-4 md:bottom-6" aria-live="polite">
      <AnimatePresence>
        {items.map((t) => (
          <motion.div
            key={t.id}
            initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 8 }}
            className="pointer-events-auto flex max-w-md items-center gap-2 rounded-full border border-line bg-overlay px-4 py-2.5 text-sm shadow-float"
          >
            {t.tone === 'bad' ? <AlertTriangle size={16} className="text-danger" /> : <CheckCircle2 size={16} className="text-signal" />}
            <span>{t.text}</span>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
