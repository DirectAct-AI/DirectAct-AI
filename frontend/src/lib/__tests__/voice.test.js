import { afterEach, describe, expect, it, vi } from 'vitest';

afterEach(() => { vi.unstubAllGlobals(); vi.resetModules(); });

describe('voice', () => {
  it('falls back gracefully when speech is unavailable', async () => {
    vi.stubGlobal('window', {});
    const voice = await import('../voice.js');
    expect(voice.isSpeechSynthesisSupported()).toBe(false);
    expect(voice.speak('hello')).toBe(false);
    expect(voice.isSpeechRecognitionSupported()).toBe(false);
    expect(voice.createRecognizer(() => {}, () => {}, () => {})).toBeNull();
  });

  it('speaks when supported and never throws if the engine fails', async () => {
    const spoken = [];
    class Utterance { constructor(text) { this.text = text; } }
    const synth = { cancel: vi.fn(), getVoices: () => [], speak: (u) => spoken.push(u.text) };
    vi.stubGlobal('SpeechSynthesisUtterance', Utterance);
    vi.stubGlobal('window', { speechSynthesis: synth });
    const voice = await import('../voice.js');
    expect(voice.speak('Please approve', 'en-US')).toBe(true);
    expect(spoken).toEqual(['Please approve']);
    synth.speak = () => { throw new Error('busy'); };
    expect(voice.speak('again')).toBe(false);
  });

  it('passes transcripts through and turns errors into guidance', async () => {
    let inst;
    class FakeRecognition { constructor() { inst = this; } start() {} stop() {} }
    vi.stubGlobal('window', { webkitSpeechRecognition: FakeRecognition });
    const voice = await import('../voice.js');
    const heard = []; const errs = [];
    const rec = voice.createRecognizer((t) => heard.push(t), (e) => errs.push(e), () => {}, 'en-IN');
    rec.start();
    expect(inst.lang).toBe('en-IN');
    inst.onresult({ results: [[{ transcript: ' Approve ' }]] });
    inst.onerror({ error: 'not-allowed' });
    expect(heard).toEqual(['Approve']);
    expect(errs[0]).toMatch(/type instead/);
  });
});
