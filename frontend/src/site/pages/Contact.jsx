import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'motion/react';
import { AlertCircle, CircleCheck, Send } from 'lucide-react';
import { contactApi, errorMessage } from '../../lib/api.js';
import { CREATORS } from '../content.js';
import { LinkedInIcon } from '../People.jsx';
import { TOPICS, validateContact } from '../contactValidation.js';
import { Container, PageHero, Reveal } from '../ui.jsx';

const field = 'mt-1.5 block w-full rounded-[10px] border bg-bg px-3.5 py-3 text-[15px] outline-none transition-colors placeholder:text-faint focus:border-ember';

export default function Contact() {
  const started = useRef(Date.now());
  const [v, setV] = useState({ name: '', email: '', topic: 'feedback', message: '', website: '' });
  const [errors, setErrors] = useState({});
  const [state, setState] = useState('idle');        // idle | sending | sent | error
  const [serverError, setServerError] = useState('');

  const set = (k) => (e) => {
    setV((s) => ({ ...s, [k]: e.target.value }));
    if (errors[k]) setErrors((x) => ({ ...x, [k]: undefined }));
  };

  const submit = async (e) => {
    e.preventDefault();
    const errs = validateContact(v);
    setErrors(errs);
    if (Object.keys(errs).length) {
      document.getElementById(`contact-${Object.keys(errs)[0]}`)?.focus();
      return;
    }
    setState('sending');
    setServerError('');
    try {
      await contactApi.send({
        name: v.name.trim(), email: v.email.trim(), topic: v.topic, message: v.message.trim(),
        website: v.website, elapsed_ms: Date.now() - started.current,
      });
      setState('sent');
    } catch (err) {
      setServerError(errorMessage(err, 'Your message could not be sent. Please try again.'));
      setState('error');
    }
  };

  const err = (k) => errors[k] && <p id={`contact-${k}-error`} className="mt-1.5 text-sm text-danger">{errors[k]}</p>;
  const aria = (k) => ({ 'aria-invalid': !!errors[k], 'aria-describedby': errors[k] ? `contact-${k}-error` : undefined });

  return (
    <>
      <PageHero
        eyebrow="Contact"
        title="Talk to the Direct Act team."
        lead="Feedback, technical questions, collaboration requests or questions about the project: send a message and the project team will read it."
      />
      <section>
        <Container className="grid gap-12 py-16 md:py-24 lg:grid-cols-[1.25fr_0.75fr] lg:gap-16">
          <Reveal>
            <div className="rounded-[20px] border border-line bg-surface p-6 sm:p-8">
              <AnimatePresence mode="wait">
                {state === 'sent' ? (
                  <motion.div key="sent" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="py-10 text-center" role="status">
                    <CircleCheck size={44} className="mx-auto text-signal" aria-hidden="true" />
                    <h2 className="mt-5 font-display text-2xl font-semibold">Message received.</h2>
                    <p className="mx-auto mt-2 max-w-sm text-muted">Thank you. The project team will read it and reply to {v.email.trim()} if a reply is needed.</p>
                    <button type="button" onClick={() => { setV({ name: '', email: '', topic: 'feedback', message: '', website: '' }); started.current = Date.now(); setState('idle'); }}
                      className="mt-6 text-sm font-medium text-ember hover:underline">Send another message</button>
                  </motion.div>
                ) : (
                  <motion.form key="form" onSubmit={submit} noValidate initial={{ opacity: 0 }} animate={{ opacity: 1 }} aria-label="Contact form">
                    <div className="grid gap-5 sm:grid-cols-2">
                      <div>
                        <label htmlFor="contact-name" className="text-sm font-medium">Name</label>
                        <input id="contact-name" autoComplete="name" value={v.name} onChange={set('name')} maxLength={100}
                          className={field + (errors.name ? ' border-danger' : ' border-line')} {...aria('name')} />
                        {err('name')}
                      </div>
                      <div>
                        <label htmlFor="contact-email" className="text-sm font-medium">Email</label>
                        <input id="contact-email" type="email" inputMode="email" autoComplete="email" value={v.email} onChange={set('email')} maxLength={254}
                          className={field + (errors.email ? ' border-danger' : ' border-line')} {...aria('email')} />
                        {err('email')}
                      </div>
                    </div>
                    <div className="mt-5">
                      <label htmlFor="contact-topic" className="text-sm font-medium">Topic</label>
                      <select id="contact-topic" value={v.topic} onChange={set('topic')} className={field + ' border-line'} {...aria('topic')}>
                        {TOPICS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
                      </select>
                      {err('topic')}
                    </div>
                    <div className="mt-5">
                      <div className="flex items-baseline justify-between">
                        <label htmlFor="contact-message" className="text-sm font-medium">Message</label>
                        <span className="font-mono text-xs text-faint" aria-live="polite">{v.message.length}/4000</span>
                      </div>
                      <textarea id="contact-message" rows={7} value={v.message} onChange={set('message')} maxLength={4000}
                        className={field + ' resize-y' + (errors.message ? ' border-danger' : ' border-line')} {...aria('message')} />
                      {err('message')}
                    </div>
                    {/* Honeypot: hidden from people and assistive tech; bots fill it. */}
                    <div className="absolute -left-[9999px] size-px overflow-hidden" aria-hidden="true">
                      <label htmlFor="contact-website">Website</label>
                      <input id="contact-website" tabIndex={-1} autoComplete="off" value={v.website} onChange={set('website')} />
                    </div>

                    {state === 'error' && (
                      <p className="mt-5 flex items-start gap-2 rounded-[10px] border border-danger/30 bg-danger-soft px-4 py-3 text-sm text-text" role="alert">
                        <AlertCircle size={17} className="mt-0.5 shrink-0 text-danger" aria-hidden="true" /> {serverError}
                      </p>
                    )}

                    <div className="mt-6 flex flex-col-reverse gap-4 sm:flex-row sm:items-center sm:justify-between">
                      <p className="text-xs leading-relaxed text-faint">
                        Your message is saved on the Direct Act server for the project team. See the <Link to="/privacy" className="underline underline-offset-2 hover:text-muted">privacy policy</Link>.
                      </p>
                      <button type="submit" disabled={state === 'sending'}
                        className="inline-flex h-12 shrink-0 items-center justify-center gap-2 rounded-[12px] bg-ember px-6 font-semibold text-on-ember transition-colors hover:bg-ember-strong disabled:opacity-60">
                        {state === 'sending' ? 'Sending…' : <>Send message <Send size={16} aria-hidden="true" /></>}
                      </button>
                    </div>
                  </motion.form>
                )}
              </AnimatePresence>
            </div>
          </Reveal>

          <Reveal delay={0.08} className="space-y-4">
            <h2 className="font-display text-xl font-semibold">Reach the creators</h2>
            <p className="text-sm leading-relaxed text-muted">For a direct conversation, you can contact the project creators on LinkedIn.</p>
            {CREATORS.map((c) => (
              <a key={c.id} href={c.linkedin} target="_blank" rel="noopener noreferrer"
                className="flex items-center gap-4 rounded-[16px] border border-line bg-surface p-4 transition-colors hover:border-line-strong"
                aria-label={`${c.name} on LinkedIn (opens in a new tab)`}>
                <img src={c.photoSmall} alt="" width="56" height="56" loading="lazy" decoding="async"
                  className={'size-14 rounded-[12px] object-cover ' + (c.tone === 'dark' ? 'bg-black' : 'bg-white')} style={{ objectPosition: c.position }} />
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold">{c.name}</span>
                  <span className="block text-sm text-muted">{c.role}</span>
                </span>
                <LinkedInIcon size={20} className="shrink-0 text-[#0a66c2] dark:text-[#4c9be8]" />
              </a>
            ))}
            <p className="pt-2 text-sm text-faint">Looking for quick answers? Try the <Link to="/faq" className="text-ember underline underline-offset-2">FAQ</Link>.</p>
          </Reveal>
        </Container>
      </section>
    </>
  );
}
