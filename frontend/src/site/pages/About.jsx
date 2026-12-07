import { Eye, Hand, Lock, Repeat2 } from 'lucide-react';
import { CreatorsGrid, GuidanceSection } from '../People.jsx';
import { CREATORS, INSTITUTION } from '../content.js';
import { Container, CtaBand, PageHero, Reveal, SectionHeading } from '../ui.jsx';

const PRINCIPLES = [
  [Eye, 'Show the work', 'Every step appears in a live trace, with a view of the task tab. Nothing happens off-screen.'],
  [Hand, 'Ask before it matters', 'Anything that spends money, sends something, publishes or deletes waits for an explicit Approve.'],
  [Lock, 'Stay out of secrets', 'Passwords, card numbers and codes are never read, typed or stored by the agent.'],
  [Repeat2, 'Adapt, don’t script', 'No per-site recipes. It reads the live page and decides the next step, so it can handle sites it has never seen.'],
];

export default function About() {
  return (
    <>
      <PageHero
        eyebrow="About Direct Act"
        title="A browser agent that does the work and keeps you in charge."
        lead="Direct Act turns a plain-language request into real steps in your own Chrome: it opens pages, reads them, fills in forms and checks the result, and it stops to ask whenever a decision belongs to you."
      />

      <section>
        <Container className="grid gap-12 py-16 md:py-24 lg:grid-cols-2 lg:gap-20">
          <div>
            <SectionHeading eyebrow="The problem" title="So much of everyday work is clicking through websites." />
          </div>
          <Reveal className="space-y-5 text-[1.05rem] leading-relaxed text-muted">
            <p>
              Comparing options, finding a document, filling the same kind of form again, collecting information spread
              across pages: these tasks are simple to describe and slow to do. Traditional automation helps only when someone
              writes a script for one specific website, and the script breaks when the site changes.
            </p>
            <p>
              Fully autonomous agents raise the opposite problem. If software can click anything on your behalf, you need to
              know what it is doing and be sure it will not pay, send or delete without you.
            </p>
            <p className="text-text">
              Direct Act was created to sit between the two: general enough to work on websites it has never seen, and careful
              enough that you stay in control of every decision that matters.
            </p>
          </Reveal>
        </Container>
      </section>

      <section className="border-t border-line bg-surface/40">
        <Container className="py-16 md:py-24">
          <SectionHeading eyebrow="How it is built" title="Four principles behind every task." />
          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {PRINCIPLES.map(([Icon, t, d], i) => (
              <Reveal key={t} delay={i * 0.05}>
                <div className="h-full rounded-[16px] border border-line bg-bg p-6">
                  <Icon size={20} className="text-ember" aria-hidden="true" />
                  <h3 className="mt-4 font-semibold">{t}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-muted">{d}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </Container>
      </section>

      <section className="border-t border-line">
        <Container className="grid gap-12 py-16 md:py-24 lg:grid-cols-2 lg:gap-20">
          <SectionHeading eyebrow="Vision" title="Software that acts for you should be as accountable as a careful assistant." />
          <Reveal className="space-y-5 text-[1.05rem] leading-relaxed text-muted">
            <p>
              The aim of Direct Act is a browser agent people can trust with real tasks: one that explains itself, remembers what
              it did, can pick up where it left off, and never treats a web page’s text as an instruction.
            </p>
            <p>
              The direction from here is about depth rather than breadth: understanding longer and more complex tasks, explaining
              each step more clearly, and making the connection to your own browser simpler. These are directions, not promises
              of specific features or dates.
            </p>
          </Reveal>
        </Container>
      </section>

      <section id="creators" className="scroll-mt-20 border-t border-line bg-surface/40">
        <Container className="py-16 md:py-24">
          <SectionHeading
            align="center"
            eyebrow="Project creators"
            title="The people who created Direct Act."
            lead={`Academic affiliation: ${INSTITUTION.department}, ${INSTITUTION.name}.`}
          />
          <div className="mt-12"><CreatorsGrid creators={[...CREATORS].reverse()} /></div>
        </Container>
      </section>

      <section id="guidance" className="scroll-mt-20 border-t border-line">
        <Container className="py-16 md:py-24">
          <GuidanceSection />
        </Container>
      </section>

      <CtaBand />
    </>
  );
}
