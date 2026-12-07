import { lazy, memo, Suspense } from 'react';
import { motion } from 'motion/react';
import { LogoMark } from '../../components/brand/Logo.jsx';
import { cx, shortTime } from '../../lib/format.js';
import { SpeakerButton } from './SpeakerButton.jsx';

const Markdown = lazy(() => import('./Markdown.jsx'));

/** Rough tone of an assistant reply, from the backend's own status prefixes. */
function toneOf(text) {
  if (/^(⚠️|🛡️)/.test(text)) return 'bad';
  if (/^(⏹️|⏳|⏸️)/.test(text)) return 'wait';
  if (text.startsWith('✅')) return 'ok';
  return 'none';
}

export const Message = memo(function Message({ msg, streaming }) {
  const mine = msg.role === 'user';
  if (mine) {
    return (
      <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}
        className="cv-auto flex justify-end">
        <div className="max-w-[88%] sm:max-w-[78%]">
          <div className="whitespace-pre-wrap break-words rounded-[18px] rounded-br-md bg-ember px-4 py-2.5 text-[15px] leading-relaxed text-on-ember">
            {msg.content}
          </div>
          <p className="mt-1 text-right text-[11px] text-faint">{shortTime(msg.created_at)}</p>
        </div>
      </motion.div>
    );
  }
  const tone = toneOf(msg.content);
  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}
      className="cv-auto flex gap-3">
      <LogoMark size={28} className="mt-0.5" />
      <div className="min-w-0 flex-1">
        <div className={cx('prose-da text-[15px]',
          tone !== 'none' && 'rounded-[14px] border px-4 py-3',
          tone === 'ok' && 'border-signal/25 bg-signal-soft/50',
          tone === 'bad' && 'border-danger/25 bg-danger-soft/60',
          tone === 'wait' && 'border-amber/25 bg-amber-soft/60')}>
          <Suspense fallback={<p className="whitespace-pre-wrap">{msg.content}</p>}>
            <Markdown>{msg.content}</Markdown>
          </Suspense>
          {streaming && <span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-breathe rounded-sm bg-ember" aria-label="Writing" />}
        </div>
        {!streaming && (
          <div className="mt-1 flex min-h-8 flex-wrap items-center gap-x-2 text-[11px] text-faint">
            <span>{shortTime(msg.created_at)}</span>
            {msg.content?.trim() && <SpeakerButton speakKey={`msg:${msg.id}`} source="message" id={msg.id} text={msg.content} />}
          </div>
        )}
      </div>
    </motion.div>
  );
});
