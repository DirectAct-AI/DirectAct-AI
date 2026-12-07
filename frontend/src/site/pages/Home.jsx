import { Link } from 'react-router-dom';
import { motion } from 'motion/react';
import {
  AppWindow, ArrowRight, BrainCircuit, FileText, Hand, History, MessageSquareText, Mic, PanelsTopLeft, ShieldCheck, Workflow,
} from 'lucide-react';
import HeroScene from '../HeroScene.jsx';
import { CREATORS, INSTITUTION } from '../content.js';
import { GuidanceSection, LinkedInIcon } from '../People.jsx';
import { FlowStrip } from '../Flow.jsx';
import {
  Container, CtaBand, Eyebrow, PrimaryButton, Reveal, SecondaryButton, SectionHeading, ease, usePrimaryCta,
} from '../ui.jsx';

const PILLARS = [
  [MessageSquareText, 'You say it', 'Type or speak a task in plain language. No scripts, no recorded macros, nothing to set up per website.'],
  [Workflow, 'It does it', 'Direct Act reads the live page, decides the next step, acts in your Chrome, and checks the result before moving on.'],
  [Hand, 'You stay in charge', 'Buying, sending, posting, deleting and sign-ins wait for your answer. Every question shows a 120-second timer.'],
];

const CAPS = [
  { icon: AppWindow, title: 'Works on websites it has never seen', body: 'Instead of site-specific scripts, it inspects each page’s links, buttons and fields and picks one typed action at a time: open, click, type, select, scroll, read, switch tabs.', span: 'lg:col-span-2' },
  { icon: BrainCircuit, title: 'Plans as it goes', body: 'The plan adapts to what the page actually shows. When something unexpected appears, it re-plans or asks.' },
  { icon: Hand, title: 'Human-in-the-Loop', body: 'Missing details, logins, two-step codes, CAPTCHAs and consequential actions pause the task and ask you, by text and voice.' },
  { icon: Mic, title: 'Voice and text', body: 'Replies and requests are read aloud in an AI voice, in English, Marathi or Hindi. Answer by typing, tapping an option or speaking.' },
  { icon: History, title: 'Remembers your tasks', body: 'A private history of the tasks you asked for: search it, ask about past work, continue unfinished tasks, or delete it.', span: 'lg:col-span-2' },
  { icon: FileText, title: 'Reads documents', body: 'PDFs and long pages are read with page references, so answers point to where they came from.' },
  { icon: PanelsTopLeft, title: 'Your Chrome, your sign-ins', body: 'With your permission in Chrome, it connects to the Chrome you already use and works in an empty task tab, so sites you are signed in to stay signed in. Your other tabs are left alone.', span: 'lg:col-span-2' },
  { icon: ShieldCheck, title: 'Careful by design', body: 'It never types passwords or card numbers, never clicks ads, and never bypasses a CAPTCHA or a security warning.', span: 'lg:col-span-2' },
];

export default function Home() {
  const cta = usePrimaryCta();
  return (
    <>
      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="grid-texture pointer-events-none absolute inset-0 -z-10" aria-hidden="true" />
        <div className="ember-bloom pointer-events-none absolute -left-40 top-10 -z-10 size-[560px] opacity-70" aria-hidden="true" />
        <Container className="grid items-center gap-12 pb-16 pt-10 md:pt-16 lg:grid-cols-[1.12fr_1fr] lg:gap-6 lg:pb-28 lg:pt-20">
          <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease }}>
            <Eyebrow>AI browser agent · works in your own Chrome</Eyebrow>
            <h1 className="mt-6 text-fluid-hero font-semibold lg:text-[clamp(3.6rem,1.4rem+3.4vw,4.9rem)]">
              Say it.
              <br />
              <span className="text-ember sm:whitespace-nowrap">Watch it happen.</span>
            </h1>
            <p className="mt-7 max-w-xl text-[1.05rem] leading-relaxed text-muted text-pretty sm:text-lg">
              Direct Act carries out tasks on the web for you. Tell it what you need by typing or speaking. It works in your
              own Chrome, shows every step as it goes, and stops to ask you before anything that matters.
            </p>
            <div className="mt-9 flex flex-col gap-3 sm:flex-row">
              <PrimaryButton to={cta.to}>{cta.label}</PrimaryButton>
              <SecondaryButton to="/how-it-works">See how it works</SecondaryButton>
            </div>
            <p className="mt-6 flex items-center gap-2 text-sm text-faint">
              <ShieldCheck size={16} className="text-signal" aria-hidden="true" />
              Asks before it buys, sends, posts or deletes.
            </p>
          </motion.div>
          <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.9, ease, delay: 0.1 }}>
            <HeroScene />
          </motion.div>
        </Container>
      </section>

      {/* Three pillars */}
      <section className="border-y border-line bg-surface/40">
        <Container className="grid gap-px py-2 md:grid-cols-3">
          {PILLARS.map(([Icon, t, d], i) => (
            <Reveal key={t} delay={i * 0.06} className="px-1 py-8 md:px-8 md:first:pl-0 md:[&:not(:first-child)]:border-l md:[&:not(:first-child)]:border-line">
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs text-faint">0{i + 1}</span>
                <Icon size={18} className="text-ember" aria-hidden="true" />
              </div>
              <h2 className="mt-4 text-xl font-semibold">{t}</h2>
              <p className="mt-2 text-sm leading-relaxed text-muted">{d}</p>
            </Reveal>
          ))}
        </Container>
      </section>

      {/* Real product preview */}
      <section>
        <Container className="py-20 md:py-28">
          <SectionHeading
            eyebrow="The workspace"
            title="One conversation. A live trace of every step."
            lead="This is the actual Direct Act workspace, paused at a confirmation. The task asked for something that cannot be undone, so it waits for your answer, with a timer, a voice option and a Stop button."
          />
          <Reveal delay={0.1} className="mt-12">
            <figure className="relative">
              <div className="ember-bloom pointer-events-none absolute -inset-x-20 -top-20 h-[70%]" aria-hidden="true" />
              <div className="relative overflow-hidden rounded-[18px] border border-line-strong bg-surface shadow-float">
                <div className="flex items-center gap-2 border-b border-line px-4 py-2.5">
                  <span className="size-2.5 rounded-full bg-line-strong" />
                  <span className="size-2.5 rounded-full bg-line-strong" />
                  <span className="size-2.5 rounded-full bg-line-strong" />
                  <span className="ml-3 truncate rounded-md bg-raised px-2.5 py-0.5 font-mono text-[11px] text-muted">Direct Act · Workspace</span>
                </div>
                <img
                  src="/assets/product/workspace-approval.webp"
                  srcSet="/assets/product/workspace-approval-720.webp 720w, /assets/product/workspace-approval.webp 1440w"
                  sizes="(min-width: 1200px) 1120px, 94vw"
                  width="1440" height="900" loading="lazy" decoding="async"
                  alt="Direct Act workspace showing a paused task with a Confirmation required card, Approve and Deny buttons, a countdown and an Answer by voice option"
                  className="block h-auto w-full"
                />
              </div>
              <figcaption className="mt-4 text-center text-sm text-faint">Screenshot of the Direct Act app (test account).</figcaption>
            </figure>
          </Reveal>
        </Container>
      </section>

      {/* Capabilities */}
      <section className="border-t border-line bg-surface/40">
        <Container className="py-20 md:py-28">
          <div className="flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
            <SectionHeading eyebrow="What it can do" title="Built to finish real tasks, carefully." />
            <Reveal><Link to="/features" className="inline-flex items-center gap-1.5 text-sm font-medium text-ember hover:underline">All features <ArrowRight size={15} /></Link></Reveal>
          </div>
          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {CAPS.map((c, i) => (
              <Reveal key={c.title} delay={(i % 4) * 0.05} className={c.span || ''}>
                <div className="group h-full rounded-[18px] border border-line bg-bg p-6 transition-colors duration-300 hover:border-line-strong sm:p-7">
                  <span className="grid size-10 place-items-center rounded-[10px] bg-ember-soft text-ember transition-transform duration-300 group-hover:-translate-y-0.5">
                    <c.icon size={19} aria-hidden="true" />
                  </span>
                  <h3 className="mt-5 text-lg font-semibold">{c.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted">{c.body}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </Container>
      </section>

      {/* How it works preview */}
      <section className="border-t border-line">
        <Container className="py-20 md:py-28">
          <SectionHeading
            eyebrow="How it works"
            title="One sentence in. A checked result out."
            lead="Every task follows the same visible path, so you always know what happened and why."
          />
          <div className="mt-14"><FlowStrip /></div>
          <Reveal className="mt-10">
            <Link to="/how-it-works" className="inline-flex items-center gap-1.5 text-sm font-medium text-ember hover:underline">
              Walk through each stage <ArrowRight size={15} />
            </Link>
          </Reveal>
        </Container>
      </section>

      {/* Creators */}
      <section className="border-t border-line bg-surface/40">
        <Container className="py-20 md:py-28">
          <SectionHeading
            align="center"
            eyebrow="The people behind it"
            title="Created by Anand Rokade and Mihir Patwardhan."
            lead={`Project Creators · ${INSTITUTION.department} · ${INSTITUTION.name}`}
          />
          <div className="mx-auto mt-12 grid max-w-3xl gap-4 sm:grid-cols-2">
            {CREATORS.map((c, i) => (
              <Reveal key={c.id} delay={i * 0.08}>
                <div className="group flex items-center gap-4 rounded-[18px] border border-line bg-bg p-4 transition-colors hover:border-line-strong">
                  <img
                    src={c.photoSmall} width="480" height={Math.round(480 * c.height / c.width)} alt={c.alt}
                    loading="lazy" decoding="async"
                    className={'size-20 shrink-0 rounded-[14px] object-cover ' + (c.tone === 'dark' ? 'bg-black' : 'bg-white')}
                    style={{ objectPosition: c.position }}
                  />
                  <div className="min-w-0">
                    <p className="font-display text-lg font-semibold">{c.name}</p>
                    <p className="text-sm text-muted">{c.role}</p>
                    <a href={c.linkedin} target="_blank" rel="noopener noreferrer" aria-label={`${c.name} on LinkedIn (opens in a new tab)`}
                      className="mt-1.5 inline-flex items-center gap-1.5 text-sm text-muted hover:text-text">
                      <LinkedInIcon size={14} className="text-[#0a66c2] dark:text-[#4c9be8]" /> LinkedIn
                    </a>
                  </div>
                </div>
              </Reveal>
            ))}
          </div>
          <div className="mt-12"><GuidanceSection compact /></div>
          <Reveal className="mt-8 text-center">
            <Link to="/creators" className="inline-flex items-center gap-1.5 text-sm font-medium text-ember hover:underline">
              Meet the creators <ArrowRight size={15} />
            </Link>
          </Reveal>
        </Container>
      </section>

      <CtaBand />
    </>
  );
}
