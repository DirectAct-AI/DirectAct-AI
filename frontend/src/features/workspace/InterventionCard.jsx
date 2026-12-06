import { useEffect, useRef, useState } from 'react';
import { motion } from 'motion/react';
import {
  AlertTriangle, AppWindow, HelpCircle, KeyRound, Mic, MicOff, Send, ShieldAlert, ShieldCheck, Square, Volume2, VolumeX, Bot,
} from 'lucide-react';
import { secondsRemaining, formatClock } from '../../lib/countdown.js';
import { interventionMeta } from '../../lib/taskModel.js';
import {
  createRecognizer, isSpeechRecognitionSupported, isSpeechSynthesisSupported, speak, stopSpeaking,
} from '../../lib/voice.js';
import { sendReply, sendCancelTask } from '../../lib/socket.js';
import { useApp } from '../../store/app.js';
import { cx } from '../../lib/format.js';

const GROUP_ICON = {
  question: HelpCircle, confirm: ShieldCheck, auth: KeyRound, captcha: Bot,
  permission: ShieldAlert, security: AlertTriangle, browser: AppWindow, stuck: HelpCircle,
};

/**
 * One Human-in-the-loop request from the backend: exact message, what is needed,
 * quick replies, text + voice reply, spoken prompt and the server's 120 s deadline.
 */
export function InterventionCard({ item }) {
  const voiceEnabled = useApp((s) => s.voiceEnabled);
  const setVoiceEnabled = useApp((s) => s.setVoiceEnabled);
  const [text, setText] = useState('');
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [note, setNote] = useState(null);
  const [left, setLeft] = useState(() => secondsRemaining(item.created_at, item.deadline_at));
  const rec = useRef(null);
  const spokenFor = useRef(null);
  const meta = interventionMeta(item.kind);
  const Icon = GROUP_ICON[meta.group] ?? HelpCircle;

  useEffect(() => {
    if (!voiceEnabled || spokenFor.current === item.intervention_id) return;
    spokenFor.current = item.intervention_id;
    const ok = speak(item.speak_text || item.message, undefined, { onStart: () => setSpeaking(true), onEnd: () => setSpeaking(false) });
    if (!ok) setNote('Voice playback isn’t available in this browser — the request is shown here.');
  }, [item.intervention_id, item.speak_text, item.message, voiceEnabled]);

  useEffect(() => {
    const id = setInterval(() => setLeft(secondsRemaining(item.created_at, item.deadline_at)), 500);
    return () => clearInterval(id);
  }, [item.created_at, item.deadline_at]);

  useEffect(() => () => { rec.current?.stop(); stopSpeaking(); }, []);

  const send = (value, channel) => {
    const reply = value.trim();
    if (!reply || item.sending) return;
    stopSpeaking();
    sendReply(item.intervention_id, item.task_id, reply, channel);
    setText('');
  };

  const listen = () => {
    if (listening) { rec.current?.stop(); return; }
    setNote(null);
    stopSpeaking();
    const r = createRecognizer(
      (t) => {
        const option = item.options.find((o) => o.toLowerCase() === t.toLowerCase());
        if (option) { send(option, 'voice'); return; }
        if (item.allow_free_text) { setText(t); setNote(`Heard “${t}”. Press send, or edit it first.`); }
        else setNote(`Heard “${t}” — please choose: ${item.options.join(', ')}.`);
      },
      (m) => setNote(m),
      () => setListening(false),
    );
    if (!r) { setNote('Voice replies aren’t supported in this browser. Type instead.'); return; }
    rec.current = r;
    setListening(true);
    r.start();
  };

  const urgent = left <= 20;
  const pct = Math.max(0, Math.min(100, (left / (item.timeout_seconds || 120)) * 100));
  const quick = item.options.filter((o) => o !== 'Cancel');
  const primary = (o) => ['Approve', 'Continue', 'Done', 'Accept', 'Retry'].includes(o);

  return (
    <motion.section
      layout
      initial={{ opacity: 0, y: 10, scale: 0.99 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 6 }}
      transition={{ duration: 0.22 }}
      role="alertdialog" aria-labelledby={`iv-${item.intervention_id}`} aria-describedby={`ivm-${item.intervention_id}`}
      className={cx('intervention-card overflow-hidden rounded-[20px] border bg-surface shadow-float',
        urgent ? 'border-danger/50' : 'border-amber/45')}
    >
      <div className="h-1 bg-raised" aria-hidden="true">
        <div className={cx('h-full transition-[width] duration-500 ease-linear', urgent ? 'bg-danger' : 'bg-amber')} style={{ width: `${pct}%` }} />
      </div>
      <div className="p-4 sm:p-5">
        <div className="flex items-start gap-3">
          <span className={cx('grid size-10 shrink-0 place-items-center rounded-[12px]', urgent ? 'bg-danger-soft text-danger' : 'bg-amber-soft text-amber')}>
            <Icon size={20} />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-amber">{meta.label} · task paused</p>
            <h3 id={`iv-${item.intervention_id}`} className="mt-0.5 font-sans text-[16px] font-semibold leading-snug">{item.title}</h3>
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <span className={cx('intervention-timer rounded-full px-2.5 py-1 font-mono text-sm tabular-nums', urgent ? 'bg-danger-soft text-danger' : 'bg-amber-soft text-amber')}
              title="When this reaches zero only this task stops — Chrome stays open" aria-label={`${left} seconds left to reply`}>
              {formatClock(left)}
            </span>
            {isSpeechSynthesisSupported() && (
              <button onClick={() => { if (voiceEnabled) stopSpeaking(); setVoiceEnabled(!voiceEnabled); }}
                className="grid size-9 place-items-center rounded-full text-muted hover:bg-raised hover:text-text"
                aria-label={voiceEnabled ? 'Mute spoken requests' : 'Read requests aloud'} title={voiceEnabled ? 'Mute spoken requests' : 'Read requests aloud'}>
                {voiceEnabled ? <Volume2 size={17} className={speaking ? 'text-ember' : ''} /> : <VolumeX size={17} />}
              </button>
            )}
          </div>
        </div>

        <p id={`ivm-${item.intervention_id}`} className="intervention-message mt-3 whitespace-pre-line text-[15px] leading-relaxed text-text/90">{item.message}</p>
        {speaking && <p className="mt-1.5 text-xs text-ember">Reading this aloud…</p>}

        {quick.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {quick.map((o) => (
              <button key={o} disabled={item.sending} onClick={() => send(o, 'text')}
                className={cx('intervention-option h-11 min-w-[6rem] rounded-ctl px-4 text-sm font-semibold transition-colors disabled:opacity-50',
                  primary(o) ? 'bg-ember text-on-ember' : 'border border-line bg-raised text-text hover:border-line-strong')}>
                {o}
              </button>
            ))}
          </div>
        )}

        {item.allow_free_text && (
          <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); send(text, 'text'); }}>
            <label htmlFor={`ivr-${item.intervention_id}`} className="sr-only">Your reply</label>
            <input id={`ivr-${item.intervention_id}`} value={text} onChange={(e) => setText(e.target.value)} maxLength={4000}
              placeholder="Type your answer…" autoComplete="off"
              className="h-11 min-w-0 flex-1 rounded-ctl border border-line bg-bg px-3.5 text-[15px] outline-none focus:border-ember" />
            <button type="submit" disabled={!text.trim() || item.sending} aria-label="Send reply"
              className="grid size-11 shrink-0 place-items-center rounded-ctl bg-ember text-on-ember disabled:opacity-40"><Send size={17} /></button>
          </form>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button onClick={listen} disabled={!isSpeechRecognitionSupported()}
            className={cx('flex h-10 items-center gap-2 rounded-full border px-3.5 text-[13px] font-medium disabled:opacity-40',
              listening ? 'border-ember bg-ember-soft text-ember' : 'border-line text-muted hover:text-text')}
            title={isSpeechRecognitionSupported() ? 'Answer by voice' : 'Voice replies aren’t supported in this browser'}>
            {listening ? <MicOff size={15} /> : <Mic size={15} />} {listening ? 'Listening… tap to stop' : 'Answer by voice'}
          </button>
          <div className="flex-1" />
          <button onClick={() => sendCancelTask(item.task_id)}
            className="flex h-10 items-center gap-2 rounded-full px-3.5 text-[13px] text-muted hover:bg-danger-soft hover:text-danger"
            title="Stop this task — Chrome stays open">
            <Square size={12} fill="currentColor" /> Stop task
          </button>
        </div>
        {(item.feedback || note) && (
          <p className="intervention-feedback mt-2 text-[13px] text-muted" aria-live="polite">{item.feedback || note}</p>
        )}
      </div>
    </motion.section>
  );
}
