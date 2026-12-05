/**
 * Voice Communication Manager (browser-native, no external services or keys).
 *
 * - speak(): reads intervention messages aloud with the Web Speech API
 *   (SpeechSynthesis). Failures never throw — the text UI always remains.
 * - createRecognizer(): voice replies via SpeechRecognition where the browser
 *   supports it (Chrome/Edge). The transcript is shown to the user, and is
 *   sent only through the same validated intervention_response path as text.
 */

const VOICE_PREF_KEY = 'directact_voice_enabled';

export function appLanguage(): string {
  try {
    return document.documentElement.lang || navigator.language || 'en-US';
  } catch {
    return 'en-US';
  }
}

export function loadVoicePreference(): boolean {
  try {
    return localStorage.getItem(VOICE_PREF_KEY) !== 'false';
  } catch {
    return true;
  }
}

export function saveVoicePreference(enabled: boolean): void {
  try {
    localStorage.setItem(VOICE_PREF_KEY, String(enabled));
  } catch {
    /* storage unavailable — keep in-memory value only */
  }
}

export function isSpeechSynthesisSupported(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined';
}

/** Speak text. Resolves true when speech was started, false when voice is unavailable. */
export function speak(text: string, lang: string = appLanguage()): boolean {
  if (!text || !isSpeechSynthesisSupported()) return false;
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang;
    utterance.rate = 1;
    const voice = window.speechSynthesis.getVoices().find((v) => v.lang?.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()));
    if (voice) utterance.voice = voice;
    window.speechSynthesis.speak(utterance);
    return true;
  } catch {
    return false;
  }
}

export function stopSpeaking(): void {
  try {
    if (isSpeechSynthesisSupported()) window.speechSynthesis.cancel();
  } catch {
    /* ignore */
  }
}

type RecognitionCtor = new () => {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  continuous: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
};

function recognitionCtor(): RecognitionCtor | null {
  if (typeof window === 'undefined') return null;
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export function isSpeechRecognitionSupported(): boolean {
  return recognitionCtor() !== null;
}

export interface Recognizer {
  start: () => void;
  stop: () => void;
}

/** Create a one-shot recognizer; returns null when voice input is not supported. */
export function createRecognizer(
  onTranscript: (text: string) => void,
  onError: (message: string) => void,
  onEnd: () => void,
  lang: string = appLanguage(),
): Recognizer | null {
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
  rec.onerror = (e) => {
    const messages: Record<string, string> = {
      'not-allowed': 'Microphone permission was denied. You can type your reply instead.',
      'service-not-allowed': 'Voice input is not allowed here. You can type your reply instead.',
      'no-speech': 'No speech was detected. Try again or type your reply.',
      'audio-capture': 'No microphone was found. You can type your reply instead.',
      network: 'Voice recognition needs a network connection. You can type your reply instead.',
    };
    onError(messages[e.error] ?? `Voice input failed (${e.error}). You can type your reply instead.`);
  };
  rec.onend = onEnd;
  return {
    start: () => {
      try {
        rec.start();
      } catch {
        onError('Voice input could not start. You can type your reply instead.');
        onEnd();
      }
    },
    stop: () => {
      try {
        rec.stop();
      } catch {
        /* ignore */
      }
    },
  };
}
