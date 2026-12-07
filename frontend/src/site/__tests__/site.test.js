import { describe, expect, it } from 'vitest';
import { CREATORS, GUIDANCE_PHRASE, INSTITUTION } from '../content.js';
import { PUBLIC_PAGES } from '../pages.js';
import { validateContact } from '../contactValidation.js';

describe('creator and guidance facts', () => {
  it('uses the exact supplied guidance phrase', () => {
    expect(GUIDANCE_PHRASE).toBe("Under the Guidance of Ms. A. R. Bankar Ma'am");
  });
  it('maps names, photos and LinkedIn URLs exactly', () => {
    expect(CREATORS.map((c) => [c.name, c.role, c.photo, c.linkedin])).toEqual([
      ['Anand Rokade', 'Project Creator', '/assets/team/anand-rokade.webp', 'https://www.linkedin.com/in/anandarokade'],
      ['Mihir Patwardhan', 'Project Creator', '/assets/team/mihir-patwardhan.webp', 'https://www.linkedin.com/in/mihir-patwardhan-838517302'],
    ]);
  });
  it('states the institution and department as supplied', () => {
    expect(INSTITUTION.name).toBe('Pune Institute of Computer Technology (PICT), Pune');
    expect(INSTITUTION.department).toBe('Electronics and Telecommunication Engineering (E&TC Engineering)');
  });
});

describe('public pages', () => {
  it('have unique paths and titles and a description each', () => {
    expect(new Set(PUBLIC_PAGES.map((p) => p.path)).size).toBe(PUBLIC_PAGES.length);
    expect(new Set(PUBLIC_PAGES.map((p) => p.title)).size).toBe(PUBLIC_PAGES.length);
    for (const p of PUBLIC_PAGES) expect(p.description.length).toBeGreaterThan(50);
  });
});

describe('contact validation', () => {
  const ok = { name: 'A', email: 'a@b.co', topic: 'feedback', message: 'Long enough message.' };
  it('accepts a valid message', () => expect(validateContact(ok)).toEqual({}));
  it('rejects missing name, bad email, unknown topic and short message', () => {
    expect(Object.keys(validateContact({ name: ' ', email: 'x', topic: 'sales', message: 'short' })).sort())
      .toEqual(['email', 'message', 'name', 'topic']);
  });
});
