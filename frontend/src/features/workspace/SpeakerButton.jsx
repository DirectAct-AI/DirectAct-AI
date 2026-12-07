import { AlertCircle, Pause, Play, RotateCcw, Square, Volume2 } from 'lucide-react';
import { useSpeech, play, pause, resume, stop, unblock, LANG_LABEL } from '../../lib/speech.js';
import { cx } from '../../lib/format.js';

/** Small animated bars shown while real audio is playing (static when reduced motion is preferred). */
export function Waveform({ active, className = '' }) {
  return (
    <span className={cx('voice-wave inline-flex h-3.5 items-end gap-[2px]', active && 'is-active', className)} aria-hidden="true">
      {[0, 1, 2, 3].map((i) => <span key={i} style={{ animationDelay: `${i * 0.12}s` }} />)}
    </span>
  );
}

const LABEL = {
  idle: 'Read this message aloud',
  generating: 'Creating voice…',
  playing: 'Pause',
  paused: 'Resume',
  stopped: 'Read this message aloud',
  completed: 'Read again',
  error: 'Voice failed — try again',
  blocked: 'Play voice',
};

/**
 * The speaker control on one message. It reads exactly this message (by its id; its visible text is
 * the fallback) and shows the real playback state. Only one message speaks at a time.
 */
export function SpeakerButton({ speakKey, source = 'message', id, text, className = '', label: idleLabel }) {
  const mine = useSpeech((s) => s.key === speakKey);
  const state = useSpeech((s) => (s.key === speakKey ? s.state : 'idle'));
  const engine = useSpeech((s) => (s.key === speakKey ? s.engine : null));
  const error = useSpeech((s) => (s.key === speakKey ? s.error : null));
  const lang = useSpeech((s) => (s.key === speakKey ? s.lang : null));
  const seg = useSpeech((s) => (s.key === speakKey ? s : null));
  const enabled = useSpeech((s) => s.prefs.enabled);
  if (!enabled) return null;

  const onMain = () => {
    if (state === 'playing') pause();
    else if (state === 'paused') resume();
    else if (state === 'blocked') unblock();
    else if (state === 'generating') stop();
    else play({ key: speakKey, source, id, text });
  };
  const busy = state === 'generating' || state === 'playing' || state === 'paused' || state === 'blocked';
  const label = state === 'generating' ? 'Creating voice… (click to cancel)' : LABEL[state] ?? LABEL.idle;

  return (
    <span className={cx('inline-flex items-center gap-1', className)}>
      <button type="button" onClick={onMain} aria-label={label} title={label} aria-pressed={state === 'playing'}
        className={cx('speaker-btn inline-flex h-8 min-w-8 items-center justify-center gap-1.5 rounded-full px-2 text-[12px] font-medium transition-colors',
          state === 'error' ? 'text-danger hover:bg-danger-soft'
            : busy ? 'bg-ember-soft text-ember' : 'text-faint hover:bg-raised hover:text-text')}>
        {state === 'generating' && <span className="size-3.5 animate-spin-slow rounded-full border-2 border-current border-r-transparent" />}
        {state === 'playing' && <><Waveform active /><Pause size={13} /></>}
        {state === 'paused' && <Play size={14} />}
        {state === 'blocked' && <><Play size={14} /> Play voice</>}
        {state === 'error' && <AlertCircle size={15} />}
        {(state === 'idle' || state === 'stopped') && <><Volume2 size={15} />{idleLabel && <span>{idleLabel}</span>}</>}
        {state === 'completed' && <RotateCcw size={14} />}
      </button>
      {(state === 'playing' || state === 'paused') && (
        <button type="button" onClick={() => stop()} aria-label="Stop reading" title="Stop"
          className="grid size-8 place-items-center rounded-full text-muted hover:bg-raised hover:text-text">
          <Square size={12} fill="currentColor" />
        </button>
      )}
      {mine && state !== 'idle' && (
        <span className="text-[11px] text-faint" aria-live="polite">
          {state === 'generating' && (seg?.segment ? `Preparing part ${seg.segment + 1}…` : 'Creating voice…')}
          {(state === 'playing' || state === 'paused') && (
            <>{engine === 'browser' ? 'Browser voice (AI voice unavailable)' : 'AI voice'}{lang && LANG_LABEL[lang] ? ` · ${LANG_LABEL[lang]}` : ''}
              {seg?.segments > 1 ? ` · ${seg.segment + 1}/${seg.segments}` : ''}{state === 'paused' ? ' · paused' : ''}</>
          )}
          {state === 'error' && <span className="text-danger">{error}</span>}
          {state === 'blocked' && 'Tap to hear it'}
        </span>
      )}
    </span>
  );
}
