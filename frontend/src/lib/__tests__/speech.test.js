import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// Fake <audio>: play() resolves (or rejects like a browser autoplay block); "ended" is fired by the test.
class FakeAudio {
  static instances = [];
  static block = false;
  constructor() { this.paused = true; FakeAudio.instances.push(this); }
  play() {
    if (FakeAudio.block) return Promise.reject(Object.assign(new Error('blocked'), { name: 'NotAllowedError' }));
    this.paused = false;
    return Promise.resolve();
  }
  pause() { this.paused = true; }
  removeAttribute() { this.src = ''; }
  end() { this.onended?.(); }
}

const calls = [];
let respond;

beforeEach(() => {
  calls.length = 0;
  FakeAudio.instances = [];
  FakeAudio.block = false;
  respond = (body) => ({ data: new Blob([new Uint8Array(2000)], { type: 'audio/wav' }),
    headers: { 'x-segment-count': '2', 'x-voice-lang': 'mr-IN', 'x-voice-name': 'Erinome', 'content-type': 'audio/wav' }, body });
  vi.stubGlobal('Audio', FakeAudio);
  vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => {}, removeItem: () => {} });
  URL.createObjectURL = () => `blob:${Math.random()}`;
  URL.revokeObjectURL = vi.fn();
  vi.doMock('../api.js', () => ({
    http: {
      post: vi.fn(async (url, body) => { calls.push(body); return respond(body); }),
      put: vi.fn(async () => ({})), get: vi.fn(async () => ({ data: {} })),
    },
  }));
});
afterEach(() => { vi.unstubAllGlobals(); vi.resetModules(); vi.doUnmock('../api.js'); });

const flush = () => new Promise((r) => setTimeout(r, 0));

describe('speech text and language', () => {
  it('reads meaning, not markup', async () => {
    const { speechText } = await import('../speech.js');
    const t = speechText('## Ready ✅\n**Total:** ₹8,400\n- [Open page](https://www.x.test/a?b=1)\n```js\nx()\n```');
    expect(t).toContain('Ready.');
    expect(t).toContain('Total: ₹8,400');
    expect(t).toContain('Open page');
    expect(t).not.toMatch(/\*\*|##|```|https:|✅/);
  });

  it('detects Marathi, Hindi and English', async () => {
    const { detectLanguage } = await import('../speech.js');
    expect(detectLanguage('तुमचा ईमेल तयार आहे.')).toBe('mr-IN');
    expect(detectLanguage('आपका ईमेल तैयार है.')).toBe('hi-IN');
    expect(detectLanguage('Your email is ready.')).toBe('en-IN');
    expect(detectLanguage('तुमचा Gmail draft तयार आहे.')).toBe('mr-IN');
  });
});

describe('playback', () => {
  it('plays the selected message segment by segment and completes', async () => {
    const s = await import('../speech.js');
    s.play({ key: 'msg:1', source: 'message', id: '1', text: 'नमस्कार' });
    expect(s.useSpeech.getState().state).toBe('generating');
    await flush(); await flush();
    expect(calls[0]).toMatchObject({ source: 'message', id: '1', segment: 0 });
    expect(calls.some((c) => c.segment === 1)).toBe(true);            // next segment prefetched
    expect(s.useSpeech.getState()).toMatchObject({ key: 'msg:1', state: 'playing', engine: 'ai', lang: 'mr-IN', segments: 2 });
    FakeAudio.instances[0].end();
    await flush(); await flush();
    expect(s.useSpeech.getState()).toMatchObject({ state: 'playing', segment: 1 });
    FakeAudio.instances[0].end();
    await flush();
    expect(s.useSpeech.getState().state).toBe('completed');
    expect(calls.filter((c) => c.segment === 1)).toHaveLength(1);       // no duplicate requests
  });

  it('pause, resume, stop; a second message stops the first', async () => {
    const s = await import('../speech.js');
    s.play({ key: 'msg:a', source: 'message', id: 'a', text: 'one' });
    await flush(); await flush();
    s.pause();
    expect(s.useSpeech.getState().state).toBe('paused');
    expect(FakeAudio.instances[0].paused).toBe(true);
    s.resume(); await flush();
    expect(s.useSpeech.getState().state).toBe('playing');
    s.play({ key: 'msg:b', source: 'message', id: 'b', text: 'two' });
    expect(FakeAudio.instances[0].paused).toBe(true);                   // old clip silenced
    await flush(); await flush();
    expect(s.useSpeech.getState()).toMatchObject({ key: 'msg:b', state: 'playing' });
    s.stop();
    expect(s.useSpeech.getState().state).toBe('stopped');
    expect(FakeAudio.instances[1].paused).toBe(true);
  });

  it('reports a blocked autoplay honestly and plays after a click', async () => {
    const s = await import('../speech.js');
    FakeAudio.block = true;
    s.play({ key: 'iv:1', source: 'intervention', id: '1', text: 'I need your help.' });
    await flush(); await flush();
    expect(s.useSpeech.getState().state).toBe('blocked');
    FakeAudio.block = false;
    s.unblock(); await flush();
    expect(s.useSpeech.getState().state).toBe('playing');
  });

  it('falls back to the labelled browser voice when the AI voice is unavailable', async () => {
    const spoken = [];
    class Utterance { constructor(text) { this.text = text; } }
    vi.stubGlobal('SpeechSynthesisUtterance', Utterance);
    vi.stubGlobal('window', { speechSynthesis: { cancel() {}, getVoices: () => [{ lang: 'en-IN', name: 'x' }], speak: (u) => { spoken.push(u); u.onstart?.(); } } });
    respond = () => { throw Object.assign(new Error('503'), { response: { status: 503, data: { detail: { code: 'rate_limited', message: 'quota' } } } }); };
    const s = await import('../speech.js');
    s.play({ key: 'msg:x', source: 'message', id: 'x', text: '**Please** approve.' });
    await flush(); await flush();
    expect(spoken[0].text).toBe('Please approve.');
    expect(s.useSpeech.getState()).toMatchObject({ state: 'playing', engine: 'browser' });
    expect(s.useSpeech.getState().error).toContain('AI voice unavailable');
  });

  it('shows an error (no fake playback) when nothing can speak', async () => {
    respond = () => { throw Object.assign(new Error('net'), { request: {} }); };
    const s = await import('../speech.js');
    s.play({ key: 'msg:y', source: 'message', id: 'y', text: 'Hello.' });
    await flush(); await flush();
    expect(s.useSpeech.getState()).toMatchObject({ state: 'error', error: 'Cannot reach the Direct Act server for voice.' });
  });

  it('reads the visible text when the reply was not saved yet', async () => {
    respond = (body) => {
      if (body.source === 'message') throw Object.assign(new Error('404'), { response: { status: 404, data: {} } });
      return { data: new Blob([new Uint8Array(2000)], { type: 'audio/wav' }), headers: { 'x-segment-count': '1' } };
    };
    const s = await import('../speech.js');
    s.play({ key: 'msg:z', source: 'message', id: 'z', text: 'Done.' });
    await flush(); await flush(); await flush();
    expect(calls[1]).toMatchObject({ source: 'text', text: 'Done.' });
    expect(s.useSpeech.getState().state).toBe('playing');
  });
});
