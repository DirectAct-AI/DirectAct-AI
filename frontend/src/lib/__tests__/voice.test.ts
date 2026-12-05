import { afterEach, describe, expect, it, vi } from 'vitest';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
});

describe('voice manager', () => {
  it('falls back gracefully when speech synthesis is unavailable', async () => {
    vi.stubGlobal('window', {});
    const voice = await import('../voice');
    expect(voice.isSpeechSynthesisSupported()).toBe(false);
    expect(voice.speak('hello')).toBe(false);
    expect(voice.isSpeechRecognitionSupported()).toBe(false);
    expect(voice.createRecognizer(() => {}, () => {}, () => {})).toBeNull();
  });

  it('speaks when supported and never throws if the engine fails', async () => {
    const spoken: string[] = [];
    class Utterance { lang = ''; rate = 1; voice: unknown = null; constructor(public text: string) {} }
    const synth = { cancel: vi.fn(), getVoices: () => [], speak: (u: Utterance) => spoken.push(u.text) };
    vi.stubGlobal('SpeechSynthesisUtterance', Utterance);
    vi.stubGlobal('window', { speechSynthesis: synth });
    const voice = await import('../voice');
    expect(voice.speak('Please approve', 'en-US')).toBe(true);
    expect(spoken).toEqual(['Please approve']);
    synth.speak = () => { throw new Error('audio device busy'); };
    expect(voice.speak('again')).toBe(false);
  });

  it('turns recognition errors into actionable text and passes transcripts through', async () => {
    let instance: any;
    class FakeRecognition {
      lang = ''; interimResults = true; maxAlternatives = 3; continuous = true;
      onresult: any = null; onerror: any = null; onend: any = null;
      constructor() { instance = this; }
      start() {} stop() {}
    }
    vi.stubGlobal('window', { webkitSpeechRecognition: FakeRecognition });
    const voice = await import('../voice');
    const heard: string[] = [];
    const errors: string[] = [];
    const rec = voice.createRecognizer((t) => heard.push(t), (e) => errors.push(e), () => {}, 'en-IN');
    expect(rec).not.toBeNull();
    rec!.start();
    expect(instance.lang).toBe('en-IN');
    instance.onresult({ results: [[{ transcript: ' Approve ' }]] });
    instance.onerror({ error: 'not-allowed' });
    expect(heard).toEqual(['Approve']);
    expect(errors[0]).toMatch(/type your reply/);
  });
});
