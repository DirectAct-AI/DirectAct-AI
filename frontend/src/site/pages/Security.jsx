import { Link } from 'react-router-dom';
import { Ban, Cookie, FileWarning, Globe, Hand, KeyRound, Lock, ServerCog, ShieldCheck, UserRoundCheck } from 'lucide-react';
import { Container, CtaBand, PageHero, Reveal, SectionHeading } from '../ui.jsx';

const LAYERS = [
  [Hand, 'Explicit approval for consequential actions', 'Sending, posting, buying, paying, booking, deleting, transferring, changing account or security settings, signing out and accepting terms each need your Approve. The approval is single-use and bound to the exact text, address and page you were shown.'],
  [KeyRound, 'No passwords, cards or codes', 'The agent never types passwords, payment-card details or one-time codes, and password and card fields are never read back. You enter them yourself, or Chrome’s password manager does.'],
  [UserRoundCheck, 'Your Chrome, with your consent', 'Connecting to your running Chrome uses Chrome’s own consent setting and its Allow dialog. Direct Act never copies your Chrome profile, and never reads or exports cookies.'],
  [Lock, 'Private sessions', 'Sign-in uses an HttpOnly, SameSite=Strict session cookie that page scripts cannot read, with CSRF protection on every change. Sessions expire after 24 hours idle or 7 days.'],
  [Globe, 'Filtered network path', 'Chrome started by Direct Act runs behind a local proxy that blocks cloud-metadata, link-local and reserved addresses always, and private-network addresses unless you allow them.'],
  [FileWarning, 'Page text is never an instruction', 'Web pages, documents and remembered page text are treated as untrusted data. Text that tries to give the agent orders is ignored.'],
  [Ban, 'No bypassing', 'CAPTCHAs, two-step checks and browser security warnings are never bypassed. Ads and sponsored links are never clicked. Executables and installers are never downloaded.'],
  [Cookie, 'Privacy-first defaults', 'Cookie banners are answered with the most privacy-preserving choice. Only the tasks you ask for are remembered.'],
  [ServerCog, 'Local by default', 'The server binds to 127.0.0.1 and serves the app, API and live connection from one origin. Only safe URL schemes can be opened: http, https and about:blank.'],
];

export default function Security() {
  return (
    <>
      <PageHero
        eyebrow="Security and trust"
        title="Powerful, because it’s careful."
        lead="An agent that can click on your behalf needs clear limits. These are the safeguards built into the current version of Direct Act."
      />
      <section>
        <Container className="py-16 md:py-24">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {LAYERS.map(([Icon, t, d], i) => (
              <Reveal key={t} delay={(i % 3) * 0.05}>
                <div className="h-full rounded-[16px] border border-line bg-surface p-6 sm:p-7">
                  <span className="grid size-10 place-items-center rounded-[10px] bg-signal-soft text-signal"><Icon size={19} aria-hidden="true" /></span>
                  <h2 className="mt-5 text-lg font-semibold">{t}</h2>
                  <p className="mt-2 text-sm leading-relaxed text-muted">{d}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </Container>
      </section>
      <section className="border-t border-line bg-surface/40">
        <Container className="py-16 md:py-20">
          <SectionHeading eyebrow="Limits" title="What these safeguards do not promise." />
          <Reveal className="mt-6 max-w-3xl space-y-4 leading-relaxed text-muted">
            <p>
              No software is free of bugs, and websites change. Direct Act reports results it could not verify as unverified, but
              you should still review important outcomes yourself. Direct Act has not been independently audited or certified.
            </p>
            <p>
              Your instructions and the parts of web pages needed to plan each step are sent to the AI provider configured on the
              server. Read the <Link to="/privacy" className="text-ember underline underline-offset-2">privacy policy</Link> for details.
            </p>
          </Reveal>
          <Reveal className="mt-8 inline-flex items-center gap-2 text-sm text-faint">
            <ShieldCheck size={16} className="text-signal" aria-hidden="true" /> Found a security problem? Tell us through the <Link to="/contact" className="text-ember underline underline-offset-2">contact page</Link>.
          </Reveal>
        </Container>
      </section>
      <CtaBand />
    </>
  );
}
