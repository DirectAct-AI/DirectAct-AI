/**
 * Direct Act voice playback.
 *
 * Primary: real AI speech made by the backend (POST /api/v1/voice/speech → audio/wav, Gemini speech
 * generation). The browser never sees an API key. Long messages come in segments: segment 0 is short
 * so audio starts quickly, and the next segment is fetched while the current one plays.
 *
 * Fallback: the browser's own SpeechSynthesis voice, only when the AI voice is unavailable and the
 * person allows it. The UI always labels it as "Browser voice", never as AI voice.
 *
 * One clip plays at a time across the whole app. States: idle → generating → playing ⇄ paused →
 * completed | stopped | error | blocked (the browser refused to start audio without a click).
 */
import { create } from 'zustand';
import { http } from './api.js';

export const SPEECH_STATES = ['idle', 'generating', 'playing', 'paused', 'stopped', 'completed', 'error', 'blocked'];

const PREFS_KEY = 'directact_voice_prefs';
export const DEFAULT_VOICE_PREFS = {
  enabled: true, auto_announce: true, voice: null, language: 'auto', rate: 1, volume: 1, browser_fallback: true,
};

function readPrefs() {
  try {
    const legacy = localStorage.getItem('directact_voice_enabled');
    const p = JSON.parse(localStorage.getItem(PREFS_KEY) || 'null');
    const base = { ...DEFAULT_VOICE_PREFS, ...(p || {}) };
    if (!p && legacy === 'false') base.auto_announce = false;
    return base;
  } catch { return { ...DEFAULT_VOICE_PREFS }; }
}

/** UI state of the one current clip (key = what is speaking, e.g. "msg:<id>" or "iv:<id>"). */
export const useSpeech = create(() => ({
  key: null, state: 'idle', engine: null, error: null, lang: null, segment: 0, segments: 0,
  prefs: readPrefs(), unlocked: false,
}));

const set = (patch) => useSpeech.setState(patch);

export function setVoicePrefs(patch, { persist = true } = {}) {
  const prefs = { ...useSpeech.getState().prefs, ...patch };
  try { localStorage.setItem(PREFS_KEY, JSON.stringify(prefs)); } catch { /* ignore */ }
  set({ prefs });
  if (current?.audio) { current.audio.volume = prefs.volume; current.audio.playbackRate = prefs.rate; }
  if (persist) http.put('/voice/preferences', prefs).catch(() => { /* kept locally; server copy next time */ });
  if (!prefs.enabled) stop();
  return prefs;
}

export async function loadVoicePrefs() {
  try {
    const p = await http.get('/voice/preferences').then((r) => r.data);
    setVoicePrefs(p, { persist: false });
  } catch { /* offline: local copy stays */ }
}

// ── speech-safe text for the browser fallback (the server does the same for AI voice) ──
export function speechText(md) {
  return String(md || '')
    .replace(/```[\s\S]*?```/g, ' (code omitted) ')
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/https?:\/\/(?:www\.)?([^/\s)]+)[^\s)]*/g, '$1')
    .replace(/`([^`\n]+)`/g, '$1')
    .replace(/<[^>\n]{1,200}>/g, ' ')
    .replace(/(?:[\u{1F000}-\u{1FAFF}\u{2300}-\u{23FF}\u{2600}-\u{27BF}]|\u{FE0F}|\u{200D})/gu, '')
    .split('\n')
    .map((l) => l.replace(/^\s{0,3}#{1,6}\s+/, '').replace(/^\s*>\s?/, '').replace(/^\s*(?:[-*+•]|\d+[.)])\s+/, '')
      .replace(/(\*\*|__|\*|_|~~)(?=\S)(.+?)(?<=\S)\1/g, '$2').replace(/\|/g, ', ').trim())
    .filter((l) => l && !/^[-:,\s]+$/.test(l))
    .map((l) => (/[.!?।:;,…]$/.test(l) ? l : `${l}.`))
    .join(' ')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

/** Same rules as the server: Devanagari → Marathi or Hindi, Latin → Indian English. */
export function detectLanguage(text) {
  const deva = (text.match(/[ऀ-ॿ]/g) || []).length;
  const latin = (text.match(/[A-Za-z]/g) || []).length;
  if (deva && deva >= (deva + latin) * 0.25) {
    const words = text.match(/[ऀ-ॿ]+/g) || [];
    const MR = new Set(['आहे', 'आहेत', 'नाही', 'मी', 'तुम्ही', 'तुमचा', 'तुमची', 'तुमचे', 'आणि', 'करू', 'करा', 'मला', 'आता', 'का', 'तयार', 'काय', 'पण', 'माझे', 'साठी', 'मध्ये']);
    const HI = new Set(['है', 'हैं', 'नहीं', 'मैं', 'आप', 'आपका', 'और', 'कर', 'करें', 'मुझे', 'क्या', 'के', 'की', 'में', 'को', 'से', 'लिए', 'हूँ', 'हो']);
    let mr = (text.match(/[ळॲ]/g) || []).length * 2;
    let hi = 0;
    for (const w of words) { if (MR.has(w)) mr += 1; if (HI.has(w)) hi += 1; }
    return mr > hi ? 'mr-IN' : 'hi-IN';
  }
  return 'en-IN';
}

export const LANG_LABEL = { 'mr-IN': 'Marathi', 'hi-IN': 'Hindi', 'en-IN': 'English (India)' };

// ── playback engine ──
let current = null;   // { key, req, audio, urls, controller, seg, count, fallback, onDone }
let token = 0;

function cleanup(c) {
  if (!c) return;
  c.controller?.abort();
  if (c.audio) { c.audio.onended = null; c.audio.onerror = null; c.audio.pause(); c.audio.removeAttribute('src'); }
  for (const u of c.urls.values()) URL.revokeObjectURL(u.url);
  c.urls.clear();
  if (c.fallback) { try { window.speechSynthesis.cancel(); } catch { /* ignore */ } }
}

async function fetchSegment(c, seg) {
  if (c.urls.has(seg)) return c.urls.get(seg);
  if (c.pending?.[seg]) return c.pending[seg];
  const p = http.post('/voice/speech', { ...c.req, segment: seg }, {
    responseType: 'blob', timeout: 90000, signal: c.controller.signal,
  }).then((r) => {
    const blob = r.data;
    if (!blob || blob.size < 100 || !String(blob.type || r.headers['content-type']).includes('audio')) {
      throw Object.assign(new Error('The voice service returned no audio.'), { code: 'bad_audio' });
    }
    const entry = {
      url: URL.createObjectURL(blob),
      count: Number(r.headers['x-segment-count'] || 1),
      lang: r.headers['x-voice-lang'] || null,
      voice: r.headers['x-voice-name'] || null,
    };
    c.urls.set(seg, entry);
    return entry;
  }).finally(() => { if (c.pending) delete c.pending[seg]; });
  c.pending = { ...(c.pending || {}), [seg]: p };
  return p;
}

async function errorFrom(e) {
  // A blob response hides FastAPI's JSON detail: read it back.
  let detail = e?.response?.data;
  if (detail instanceof Blob) { try { detail = JSON.parse(await detail.text()); } catch { detail = null; } }
  const d = detail?.detail;
  const status = e?.response?.status;
  if (e?.code === 'ERR_CANCELED' || e?.name === 'CanceledError') return { canceled: true };
  if (!e?.response && e?.request) return { message: 'Cannot reach the Direct Act server for voice.', code: 'network' };
  if (status === 429) return { message: 'Too many voice requests. Please wait a moment.', code: 'rate_limited' };
  if (d && typeof d === 'object') return { message: d.message, code: d.code, lang: d.lang };
  return { message: typeof d === 'string' ? d : (e?.message || 'Voice failed.'), code: e?.code || 'error' };
}

function playUrl(c, my, entry) {
  const { prefs } = useSpeech.getState();
  const audio = c.audio;
  audio.src = entry.url;
  audio.volume = prefs.volume;
  audio.playbackRate = prefs.rate;
  audio.preservesPitch = true;
  audio.onended = () => advance(c, my);
  audio.onerror = () => { if (my === token) fail(c, my, { message: 'The audio could not be decoded by this browser.', code: 'decode' }); };
  return audio.play().then(() => {
    if (my !== token) return;
    set({ key: c.key, state: 'playing', engine: 'ai', error: null, segment: c.seg, segments: c.count, lang: entry.lang || c.lang });
    c.onStart?.();
  }).catch((err) => {
    if (my !== token) return;
    if (err?.name === 'NotAllowedError') {
      set({ key: c.key, state: 'blocked', engine: 'ai', error: 'Your browser needs a click before Direct Act can speak.' });
      c.onBlocked?.();
    } else {
      fail(c, my, { message: 'This browser could not play the audio.', code: 'play' });
    }
  });
}

async function advance(c, my) {
  if (my !== token) return;
  const next = c.seg + 1;
  if (next >= c.count) {
    set({ state: 'completed', segment: c.seg });
    c.onEnd?.('completed');
    cleanup(c);
    current = null;
    return;
  }
  c.seg = next;
  set({ state: 'generating', segment: next });
  try {
    const entry = await fetchSegment(c, next);
    if (my !== token) return;
    fetchSegment(c, next + 1 < c.count ? next + 1 : next).catch(() => {});   // prefetch
    await playUrl(c, my, entry);
  } catch (e) {
    if (my === token) fail(c, my, await errorFrom(e));
  }
}

function pickBrowserVoice(lang) {
  const voices = window.speechSynthesis.getVoices();
  const l = lang.toLowerCase();
  return voices.find((v) => v.lang?.toLowerCase() === l)
    ?? voices.find((v) => v.lang?.toLowerCase().startsWith(l.slice(0, 2)) && /in$/i.test(v.lang))
    ?? voices.find((v) => v.lang?.toLowerCase().startsWith(l.slice(0, 2)))
    ?? null;
}

function browserFallback(c, my, err) {
  const supported = typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined';
  if (!supported || !c.text) return false;
  const lang = c.lang || detectLanguage(c.text);
  const voice = pickBrowserVoice(lang);
  if (!voice && lang !== 'en-IN') return false;   // no voice for this language: show the error instead of mispronouncing
  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(c.text);
    u.lang = voice?.lang || lang;
    if (voice) u.voice = voice;
    const { prefs } = useSpeech.getState();
    u.rate = prefs.rate;
    u.volume = prefs.volume;
    u.onstart = () => { if (my === token) { set({ state: 'playing' }); c.onStart?.(); } };
    u.onend = () => { if (my === token) { set({ state: 'completed' }); c.onEnd?.('completed'); current = null; } };
    u.onerror = () => { if (my === token) set({ state: 'error', error: 'The browser voice failed too.' }); };
    c.fallback = true;
    set({ key: c.key, state: 'generating', engine: 'browser', lang, error: `AI voice unavailable (${err.message}) — using this browser’s voice.` });
    window.speechSynthesis.speak(u);
    return true;
  } catch { return false; }
}

function fail(c, my, err) {
  if (err?.canceled || my !== token) return;
  if (c.seg === 0 && useSpeech.getState().prefs.browser_fallback && c.allowFallback && browserFallback(c, my, err)) return;
  set({ key: c.key, state: 'error', engine: 'ai', error: err.message || 'Voice failed.' });
  c.onEnd?.('error');
  cleanup(c);
  current = null;
}

/**
 * Speak something. source: "message" (id = saved assistant message id), "intervention" (id) or "text".
 * text: the visible text (used for the browser fallback and when a message was not saved).
 * Returns immediately; follow progress with useSpeech().
 */
export function play({ key, source, id, text, onStart, onEnd, onBlocked, allowFallback = true }) {
  const { prefs } = useSpeech.getState();
  if (!prefs.enabled) { set({ key, state: 'error', engine: null, error: 'Voice is turned off in Settings.' }); return; }
  stop({ silent: true });
  const my = ++token;
  const clean = speechText(text);
  const c = {
    key, text: clean, lang: prefs.language !== 'auto' ? prefs.language : detectLanguage(clean),
    req: { source, id, text: source === 'text' ? String(text).slice(0, 4000) : undefined, voice: prefs.voice || undefined,
      language: prefs.language !== 'auto' ? prefs.language : undefined },
    audio: new Audio(), urls: new Map(), controller: new AbortController(), seg: 0, count: 1,
    onStart, onEnd, onBlocked, allowFallback,
  };
  current = c;
  set({ key, state: 'generating', engine: 'ai', error: null, segment: 0, segments: 0, lang: c.lang });
  (async () => {
    try {
      let entry;
      try {
        entry = await fetchSegment(c, 0);
      } catch (e) {
        // A reply shown before it was saved (or a local notice): read its visible text instead.
        if (source === 'message' && e?.response?.status === 404 && text) {
          c.req = { ...c.req, source: 'text', id: undefined, text: String(text).slice(0, 4000) };
          entry = await fetchSegment(c, 0);
        } else throw e;
      }
      if (my !== token) return;
      c.count = entry.count;
      if (c.count > 1) fetchSegment(c, 1).catch(() => {});
      await playUrl(c, my, entry);
    } catch (e) {
      fail(c, my, await errorFrom(e));
    }
  })();
}

export function pause() {
  if (!current) return;
  if (current.fallback) { window.speechSynthesis.pause(); set({ state: 'paused' }); return; }
  current.audio.pause();
  set({ state: 'paused' });
}

export function resume() {
  if (!current) return;
  if (current.fallback) { window.speechSynthesis.resume(); set({ state: 'playing' }); return; }
  const my = token;
  current.audio.play().then(() => { if (my === token) set({ state: 'playing', error: null }); })
    .catch(() => { if (my === token) set({ state: 'blocked', error: 'Your browser needs a click before Direct Act can speak.' }); });
}

export function stop({ silent = false } = {}) {
  const c = current;
  token += 1;
  current = null;
  if (c) { cleanup(c); c.onEnd?.('stopped'); }
  if (!silent) set({ state: c ? 'stopped' : useSpeech.getState().state });
}

/** A click on "Play voice" after the browser blocked autoplay: plays the prepared audio. */
export function unblock() {
  if (!current) return;
  set({ unlocked: true });
  resume();
}

export function isCurrent(key) { return useSpeech.getState().key === key; }
