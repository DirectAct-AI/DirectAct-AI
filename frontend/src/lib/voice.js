/**
 * Browser-native voice (Web Speech API): speech output for agent requests and
 * one-shot speech recognition for replies. Never throws — text always works.
 */
const VOICE_PREF_KEY = 'directact_voice_enabled';

export function appLanguage() {
  try { return document.documentElement.lang || navigator.language || 'en-US'; } catch { return 'en-US'; }
}

export function loadVoicePreference() {
  try { return localStorage.getItem(VOICE_PREF_KEY) !== 'false'; } catch { return true; }
}

export function saveVoicePreference(enabled) {
  try { localStorage.setItem(VOICE_PREF_KEY, String(enabled)); } catch { /* ignore */ }
}

export function isSpeechSynthesisSupported() {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined';
}

/** Speak text; returns true when speech started, false when unavailable. */
export function speak(text, lang = appLanguage(), handlers = {}) {
  if (!text || !isSpeechSynthesisSupported()) return false;
  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang;
    u.rate = 1;
    const voice = window.speechSynthesis.getVoices()
      .find((v) => v.lang?.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()));
    if (voice) u.voice = voice;
    if (handlers.onStart) u.onstart = handlers.onStart;
    if (handlers.onEnd) { u.onend = handlers.onEnd; u.onerror = handlers.onEnd; }
    window.speechSynthesis.speak(u);
    return true;
  } catch {
    return false;
  }
}

export function stopSpeaking() {
  try { if (isSpeechSynthesisSupported()) window.speechSynthesis.cancel(); } catch { /* ignore */ }
}

function recognitionCtor() {
  if (typeof window === 'undefined') return null;
  return window.SpeechRecognition ?? window.webkitSpeechRecognition ?? null;
}

export function isSpeechRecognitionSupported() {
  return recognitionCtor() !== null;
}

export const RECOGNITION_ERRORS = {
  'not-allowed': 'Microphone permission was denied. You can type instead.',
  'service-not-allowed': 'Voice input is not allowed here. You can type instead.',
  'no-speech': 'No speech was detected. Try again or type instead.',
  'audio-capture': 'No microphone was found. You can type instead.',
  network: 'Voice recognition needs a network connection. You can type instead.',
  aborted: 'Voice input stopped.',
};

/** One-shot recognizer, or null when the browser has no speech recognition. */
export function createRecognizer(onTranscript, onError, onEnd, lang = appLanguage()) {
  const Ctor = recognitionCtor();
  if (!Ctor) return null;
  const rec = new Ctor();
  rec.lang = lang;
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  rec.continuous = false;
  rec.onresult = (e) => {
    const transcript = e.results?.[0]?.[0]?.transcript?.trim() ?? '';
    if (transcript) onTranscript(transcript);
  };
  rec.onerror = (e) => onError(RECOGNITION_ERRORS[e.error] ?? `Voice input failed (${e.error}). You can type instead.`);
  rec.onend = onEnd;
  return {
    start() {
      try { rec.start(); } catch { onError('Voice input could not start. You can type instead.'); onEnd(); }
    },
    stop() { try { rec.stop(); } catch { /* ignore */ } },
  };
}
