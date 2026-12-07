import { Link } from 'react-router-dom';
import { ChevronDown } from 'lucide-react';
import { Container, CtaBand, PageHero, Reveal } from '../ui.jsx';

const FAQ = [
  ['Getting started', [
    ['What is Direct Act?', 'Direct Act is an AI agent that carries out tasks on the web for you in Google Chrome. You describe a task in plain language, by typing or speaking, and it plans and performs the browser steps, shows each one, and asks you before anything consequential.'],
    ['Which browser does it work with?', 'Google Chrome. Direct Act only controls Chrome. It does not control your desktop or other applications.'],
    ['How do I connect my Chrome?', <>Sign in to Direct Act and open the <strong>Browser</strong> page. In Chrome, open <code>chrome://inspect/#remote-debugging</code> and turn on remote debugging for this browser. Then authorize your Chrome profile in Direct Act, press Connect, and click <strong>Allow</strong> in the dialog Chrome shows. This needs a recent Chrome version that offers this consent setting.</>],
    ['Will it use my existing sign-ins?', 'When connected to your running Chrome, it works in that Chrome with the sites you are already signed in to. If a site still shows a sign-in page, Direct Act does not pretend you are signed in: it asks you to sign in.'],
    ['Is there an alternative to connecting my everyday Chrome?', 'Yes. On the Browser page you can choose a separate Chrome profile managed by Direct Act. It starts signed out, so you sign in to your sites there once. It is only used when you choose it, never as a silent fallback.'],
  ]],
  ['Using it', [
    ['How does the browser automation work?', <>For each step, Direct Act reads the live page (text, links, buttons and fields), an AI planner chooses one action from a fixed set, the action runs in the task tab, and the result is checked before the next step. See <Link to="/how-it-works">How it works</Link>.</>],
    ['Does Direct Act support voice?', 'Yes. Every reply and every request has a speaker button that reads it aloud with an AI voice in English, Marathi or Hindi, and requests that pause a task can be announced automatically. You can reply by voice where your browser supports speech recognition, or type or tap an option. Text is always shown, so nothing depends on audio.'],
    ['How does Human-in-the-Loop work?', 'When Direct Act needs information, a decision, a sign-in, a code, or your approval, it pauses the task and asks in the conversation. You have 120 seconds to answer. If there is no reply, only that task stops; your browser stays open and the task can be continued later.'],
    ['Which actions need my approval?', 'Sending, posting, buying, paying, booking, deleting, transferring, changing account or security settings, signing out and accepting terms. Each approval covers one action, on the exact page and text you were shown.'],
    ['Can it continue a task later?', 'Yes. Say “continue my previous task” or use the continue button in History. It re-checks the live page first and does not repeat steps it already finished.'],
  ]],
  ['Privacy and security', [
    ['How does persistent memory work?', 'Direct Act remembers the browser tasks you ask it to do, per account: the request, sites visited, what was verified, your replies, and a checkpoint. It does not record your other browsing. Text is redacted before it is stored, and you can search, continue or delete tasks, delete everything, or delete tasks older than a chosen number of days.'],
    ['Does it see my passwords?', 'No. The agent never reads, types or stores passwords, payment-card numbers or one-time codes. For sign-ins, Chrome’s own password manager fills your saved account and you press Sign in.'],
    ['How is browser security handled?', <>Connections to your Chrome need Chrome’s own consent. Page content is treated as data, never as instructions. Consequential actions need approval, CAPTCHAs and warnings are never bypassed, and Chrome started by Direct Act runs behind a filtering proxy. Details on the <Link to="/security">Security</Link> page.</>],
    ['What is sent to the AI provider?', <>Your instruction and the parts of the page needed to plan the next step are sent to the AI provider configured on the server (Google Gemini or OpenAI). See the <Link to="/privacy">privacy policy</Link>.</>],
  ]],
];

export default function Faq() {
  return (
    <>
      <PageHero eyebrow="FAQ" title="Questions, answered." lead="Short answers based on how Direct Act works today." />
      <section>
        <Container className="grid gap-12 py-16 md:py-24 lg:grid-cols-[0.6fr_1.4fr]">
          <nav aria-label="FAQ sections" className="lg:sticky lg:top-28 lg:self-start">
            <ul className="flex flex-wrap gap-2 lg:flex-col lg:gap-1">
              {FAQ.map(([group]) => (
                <li key={group}>
                  <a href={`#${group.toLowerCase().replace(/\W+/g, '-')}`} className="block rounded-full border border-line px-3.5 py-1.5 text-sm text-muted hover:text-text lg:rounded-[10px] lg:border-transparent lg:px-3 lg:py-2 lg:hover:bg-surface">{group}</a>
                </li>
              ))}
            </ul>
          </nav>
          <div className="space-y-14">
            {FAQ.map(([group, items]) => (
              <section key={group} id={group.toLowerCase().replace(/\W+/g, '-')} className="scroll-mt-24">
                <h2 className="font-display text-2xl font-semibold">{group}</h2>
                <div className="mt-5 divide-y divide-line overflow-hidden rounded-[16px] border border-line bg-surface">
                  {items.map(([q, a]) => (
                    <Reveal key={q} y={8}>
                      <details className="group">
                        <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-5 font-medium sm:px-6 [&::-webkit-details-marker]:hidden">
                          {q}
                          <ChevronDown size={18} className="shrink-0 text-faint transition-transform duration-300 group-open:rotate-180" aria-hidden="true" />
                        </summary>
                        <div className="prose-site -mt-1 max-w-none px-5 pb-6 text-[0.95rem] sm:px-6 [&>*:first-child]:mt-0">
                          <p>{a}</p>
                        </div>
                      </details>
                    </Reveal>
                  ))}
                </div>
              </section>
            ))}
          </div>
        </Container>
      </section>
      <CtaBand title="Still have a question?" lead="Ask the project team through the contact page." action={{ to: '/contact', label: 'Contact us' }} />
    </>
  );
}
