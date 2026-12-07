import { Link } from 'react-router-dom';
import { Clock3, KeyRound, LogIn, ShieldAlert, ShoppingCart, HelpCircle, Bot, Ban } from 'lucide-react';
import { FLOW_STAGES, FlowStrip } from '../Flow.jsx';
import { Container, CtaBand, PageHero, Reveal, SectionHeading } from '../ui.jsx';

const ASKS = [
  [HelpCircle, 'Something is unclear or missing', 'Which account? Which date? It asks rather than guesses.'],
  [ShoppingCart, 'An action has consequences', 'Buying, paying, booking, sending, posting, deleting, transferring or changing account settings.'],
  [LogIn, 'A site needs you to sign in', 'It brings the sign-in form forward so Chrome’s own password manager can fill it. You press Sign in.'],
  [KeyRound, 'A code or a CAPTCHA appears', 'Two-step codes and CAPTCHAs are yours to complete. It never tries to get around them.'],
  [ShieldAlert, 'Chrome shows a security warning', 'Warnings are never clicked through on your behalf.'],
  [Bot, 'It cannot confirm the result', 'If it cannot verify that a step worked, it says so and asks how to continue.'],
];

const CONNECT = [
  ['Create your account', 'Sign up for Direct Act and sign in. Your tasks and history are kept per account.'],
  ['Allow the connection in Chrome', 'In Chrome, open chrome://inspect/#remote-debugging and turn on remote debugging for this browser. This is Chrome’s own consent setting.'],
  ['Connect and approve', 'On Direct Act’s Browser page, authorize your Chrome profile and press Connect. Chrome asks you to Allow the connection.'],
];

export default function HowItWorks() {
  return (
    <>
      <PageHero
        eyebrow="How it works"
        title="From one sentence to a checked result."
        lead="Direct Act does not follow recorded scripts. For every task it understands the goal, looks at the live page, takes one step, checks it, and repeats until the task is done or it needs you."
      />

      <section>
        <Container className="py-16 md:py-24">
          <FlowStrip />
        </Container>
      </section>

      <section className="border-t border-line">
        <Container className="py-16 md:py-24">
          <SectionHeading eyebrow="Stage by stage" title="What happens at each step." />
          <ol className="mt-12 space-y-4">
            {FLOW_STAGES.map((s, i) => (
              <Reveal as="li" key={s.key} delay={0.03}>
                <div className="grid gap-5 rounded-[18px] border border-line bg-surface p-6 md:grid-cols-[auto_1fr_minmax(0,0.9fr)] md:items-start md:gap-8 md:p-8">
                  <div className="flex items-center gap-4 md:flex-col md:items-start">
                    <span className="grid size-12 place-items-center rounded-[12px] bg-ember-soft text-ember"><s.icon size={22} aria-hidden="true" /></span>
                    <span className="font-mono text-xs text-faint">Stage 0{i + 1}</span>
                  </div>
                  <div>
                    <h3 className="text-xl font-semibold">{s.title}</h3>
                    <p className="mt-2 leading-relaxed text-muted">{s.body}</p>
                  </div>
                  <div className="rounded-[12px] border border-dashed border-line-strong bg-bg px-4 py-3">
                    <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">Example</p>
                    <p className="mt-1.5 font-mono text-[13px] leading-relaxed text-text">{s.example}</p>
                  </div>
                </div>
              </Reveal>
            ))}
          </ol>
        </Container>
      </section>

      <section className="border-t border-line bg-surface/40">
        <Container className="py-16 md:py-24">
          <SectionHeading
            eyebrow="Human-in-the-Loop"
            title="When Direct Act stops and asks you."
            lead="A question appears in the conversation and is read aloud. Answer by typing, tapping an option, or speaking."
          />
          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {ASKS.map(([Icon, t, d], i) => (
              <Reveal key={t} delay={(i % 3) * 0.05}>
                <div className="h-full rounded-[16px] border border-line bg-bg p-6">
                  <Icon size={20} className="text-amber" aria-hidden="true" />
                  <h3 className="mt-4 font-semibold">{t}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-muted">{d}</p>
                </div>
              </Reveal>
            ))}
          </div>
          <Reveal className="mt-8 flex items-start gap-3 rounded-[16px] border border-amber/30 bg-amber-soft p-5 text-sm">
            <Clock3 size={18} className="mt-0.5 shrink-0 text-amber" aria-hidden="true" />
            <p className="text-text">
              <strong className="font-semibold">You have 120 seconds to answer.</strong>{' '}
              <span className="text-muted">If there is no reply in time, only that task stops. Your browser stays open and the task’s saved progress stays in your history, so you can continue it later.</span>
            </p>
          </Reveal>
          <Reveal className="mt-4 flex items-start gap-3 rounded-[16px] border border-line bg-bg p-5 text-sm">
            <Ban size={18} className="mt-0.5 shrink-0 text-danger" aria-hidden="true" />
            <p className="text-muted">Every approval covers one action only, on the exact page and text you were shown. Approving one purchase does not approve the next.</p>
          </Reveal>
        </Container>
      </section>

      <section className="border-t border-line">
        <Container className="py-16 md:py-24">
          <SectionHeading
            eyebrow="Getting started"
            title="Connect your own Chrome in three steps."
            lead="Direct Act works in the Chrome you already use, with the sites you are already signed in to. Chrome asks for your permission before any connection."
          />
          <ol className="mt-12 grid gap-4 md:grid-cols-3">
            {CONNECT.map(([t, d], i) => (
              <Reveal as="li" key={t} delay={i * 0.06}>
                <div className="h-full rounded-[18px] border border-line bg-surface p-6 sm:p-7">
                  <span className="font-display text-4xl font-semibold text-ember">{i + 1}</span>
                  <h3 className="mt-4 text-lg font-semibold">{t}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted">{d}</p>
                </div>
              </Reveal>
            ))}
          </ol>
          <Reveal className="mt-6 text-sm text-faint">
            Needs a recent version of Chrome that offers this consent setting. Questions? See the <Link to="/faq" className="text-ember underline underline-offset-2">FAQ</Link>.
          </Reveal>
        </Container>
      </section>

      <CtaBand />
    </>
  );
}
