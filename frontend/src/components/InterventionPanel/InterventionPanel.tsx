import React, { useEffect, useRef, useState } from 'react';
import { Mic, MicOff, Send, Volume2, VolumeX, XCircle } from 'lucide-react';
import { useAppStore, type PendingIntervention } from '../../store/appStore';
import { secondsRemaining } from '../../lib/countdown';
import { createRecognizer, isSpeechRecognitionSupported, isSpeechSynthesisSupported, speak, stopSpeaking, type Recognizer } from '../../lib/voice';

interface Props {
  sessionId: string | null;
  onRespond: (interventionId: string, taskId: string, text: string, channel: 'text' | 'voice') => void;
  onCancelTask: (taskId: string) => void;
}

/**
 * Shows every pending Human-in-the-Loop request for the active session:
 * text + spoken message, 120 s countdown, quick options, free-text and voice replies.
 * Replies are bound to the exact intervention_id + task_id.
 */
export const InterventionPanel: React.FC<Props> = ({ sessionId, onRespond, onCancelTask }) => {
  const interventions = useAppStore((s) => s.interventions);
  const voiceEnabled = useAppStore((s) => s.voiceEnabled);
  const setVoiceEnabled = useAppStore((s) => s.setVoiceEnabled);
  const pending = Object.values(interventions)
    .filter((i) => i.session_id === sessionId)
    .sort((a, b) => a.received_at - b.received_at);

  if (pending.length === 0) return null;
  return (
    <div className="intervention-panel" role="region" aria-label="DirectAct needs your input">
      {pending.map((item) => (
        <InterventionCard
          key={item.intervention_id}
          item={item}
          voiceEnabled={voiceEnabled}
          onToggleVoice={() => setVoiceEnabled(!voiceEnabled)}
          onRespond={onRespond}
          onCancelTask={onCancelTask}
        />
      ))}
    </div>
  );
};

const InterventionCard: React.FC<{
  item: PendingIntervention;
  voiceEnabled: boolean;
  onToggleVoice: () => void;
  onRespond: Props['onRespond'];
  onCancelTask: Props['onCancelTask'];
}> = ({ item, voiceEnabled, onToggleVoice, onRespond, onCancelTask }) => {
  const [text, setText] = useState('');
  const [listening, setListening] = useState(false);
  const [voiceNote, setVoiceNote] = useState<string | null>(null);
  const [left, setLeft] = useState(() => secondsRemaining(item.created_at, item.deadline_at));
  const recognizer = useRef<Recognizer | null>(null);
  const spokenFor = useRef<string | null>(null);

  // Speak each new request once (text stays visible regardless).
  useEffect(() => {
    if (!voiceEnabled || spokenFor.current === item.intervention_id) return;
    spokenFor.current = item.intervention_id;
    if (!speak(item.speak_text || item.message)) {
      setVoiceNote('Voice output is unavailable in this browser — the message is shown above.');
    }
  }, [item.intervention_id, item.speak_text, item.message, voiceEnabled]);

  useEffect(() => {
    const id = setInterval(() => setLeft(secondsRemaining(item.created_at, item.deadline_at)), 500);
    return () => clearInterval(id);
  }, [item.created_at, item.deadline_at]);

  useEffect(() => () => {
    recognizer.current?.stop();
    stopSpeaking();
  }, []);

  const send = (value: string, channel: 'text' | 'voice') => {
    const reply = value.trim();
    if (!reply || item.sending) return;
    onRespond(item.intervention_id, item.task_id, reply, channel);
    setText('');
  };

  const startVoice = () => {
    setVoiceNote(null);
    const rec = createRecognizer(
      (transcript) => {
        setText(transcript);
        // Quick options are matched exactly; anything else is shown for the user to review and send.
        const option = item.options.find((o) => o.toLowerCase() === transcript.toLowerCase());
        if (option) send(option, 'voice');
        else if (item.allow_free_text) setVoiceNote(`Heard: "${transcript}". Press Send to submit it, or edit it first.`);
        else setVoiceNote(`Heard "${transcript}" — please say or click one of: ${item.options.join(', ')}.`);
      },
      (message) => setVoiceNote(message),
      () => setListening(false),
    );
    if (!rec) {
      setVoiceNote('Voice input is not supported in this browser. Please type your reply.');
      return;
    }
    recognizer.current = rec;
    setListening(true);
    rec.start();
  };

  const urgent = left <= 20;
  const quickOptions = item.options.filter((o) => o !== 'Cancel');
  return (
    <div className={`intervention-card ${urgent ? 'urgent' : ''}`} aria-live="assertive">
      <div className="intervention-head">
        <strong>⏸️ {item.title}</strong>
        <span className="intervention-timer" title="The task stops automatically when this reaches 0">
          {left}s
        </span>
        {isSpeechSynthesisSupported() && (
          <button className="btn-icon btn" onClick={onToggleVoice} title={voiceEnabled ? 'Mute voice' : 'Enable voice'}>
            {voiceEnabled ? <Volume2 size={14} /> : <VolumeX size={14} />}
          </button>
        )}
      </div>
      <p className="intervention-message">{item.message}</p>
      <div className="intervention-progress" style={{ width: `${Math.min(100, (left / item.timeout_seconds) * 100)}%` }} />

      {quickOptions.length > 0 && (
        <div className="intervention-options">
          {quickOptions.map((opt) => (
            <button key={opt} className="btn intervention-option" disabled={item.sending} onClick={() => send(opt, 'text')}>
              {opt}
            </button>
          ))}
        </div>
      )}

      {item.allow_free_text && (
        <div className="intervention-reply">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') send(text, 'text'); }}
            placeholder="Type your reply…"
            aria-label="Reply to DirectAct"
            maxLength={4000}
          />
          <button className="btn" onClick={() => send(text, 'text')} disabled={!text.trim() || item.sending} title="Send reply">
            <Send size={14} />
          </button>
        </div>
      )}

      <div className="intervention-footer">
        {isSpeechRecognitionSupported() && (
          <button
            className="btn btn-ghost"
            onClick={() => (listening ? recognizer.current?.stop() : startVoice())}
            title="Answer by voice"
          >
            {listening ? <MicOff size={14} /> : <Mic size={14} />} {listening ? 'Listening…' : 'Speak'}
          </button>
        )}
        <button className="btn btn-ghost" onClick={() => onCancelTask(item.task_id)} title="Stop this task (Chrome stays open)">
          <XCircle size={14} /> Cancel task
        </button>
      </div>
      {item.feedback && <p className="intervention-feedback">{item.feedback}</p>}
      {voiceNote && <p className="intervention-feedback">{voiceNote}</p>}
    </div>
  );
};
