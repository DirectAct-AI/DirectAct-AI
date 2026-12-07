import { motion } from 'motion/react';
import { ArrowUpRight, Building2, CircuitBoard } from 'lucide-react';
import { cx } from '../lib/format.js';
import { CREATORS, GUIDANCE_PHRASE, INSTITUTION } from './content.js';
import { Reveal, ease } from './ui.jsx';

export function LinkedInIcon({ size = 16, className = '' }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} className={className} aria-hidden="true" fill="currentColor">
      <path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.34V9h3.42v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z" />
    </svg>
  );
}

export function CreatorCard({ creator, index = 0 }) {
  const c = creator;
  return (
    <Reveal delay={index * 0.08} as="article" className="h-full">
      <div
        className="group relative flex h-full flex-col overflow-hidden rounded-[20px] border border-line bg-surface transition-[transform,border-color,box-shadow] duration-500 hover-device:hover:-translate-y-1 hover-device:hover:border-line-strong hover-device:hover:shadow-float"
        data-testid={`creator-${c.id}`}
      >
        {/* trace accent grows on hover */}
        <span className="absolute inset-x-0 top-0 z-10 h-0.5 origin-left scale-x-[0.18] bg-ember transition-transform duration-700 group-hover:scale-x-100" aria-hidden="true" />
        <div className={cx('relative aspect-[4/5] overflow-hidden', c.tone === 'dark' ? 'bg-black' : 'bg-white')}>
          <img
            src={c.photo}
            srcSet={`${c.photoSmall} 480w, ${c.photo} 960w`}
            sizes="(min-width: 1024px) 420px, (min-width: 640px) 45vw, 92vw"
            width={c.width}
            height={c.height}
            alt={c.alt}
            loading="lazy"
            decoding="async"
            className="size-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.035]"
            style={{ objectPosition: c.position }}
          />
        </div>
        <div className="relative flex flex-1 flex-col border-t border-line px-6 pb-6 pt-6 sm:px-7 sm:pb-7">
          <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-ember/30 bg-ember-soft px-2.5 py-1 font-mono text-[10.5px] font-medium uppercase tracking-[0.14em] text-ember">
            {c.role}
          </span>
          <h3 className="mt-3 font-display text-[1.75rem] font-semibold leading-tight">{c.name}</h3>
          <dl className="mt-4 space-y-2.5 text-sm text-muted">
            <div className="flex gap-2.5">
              <dt className="sr-only">Institution</dt>
              <Building2 size={16} className="mt-0.5 shrink-0 text-faint" aria-hidden="true" />
              <dd>{INSTITUTION.name}</dd>
            </div>
            <div className="flex gap-2.5">
              <dt className="sr-only">Department</dt>
              <CircuitBoard size={16} className="mt-0.5 shrink-0 text-faint" aria-hidden="true" />
              <dd>{INSTITUTION.department}</dd>
            </div>
          </dl>
          <a
            href={c.linkedin}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-6 inline-flex h-11 w-fit items-center gap-2 rounded-[10px] border border-line px-4 text-sm font-medium transition-colors hover:border-[#0a66c2] hover:text-text"
            aria-label={`${c.name} on LinkedIn (opens in a new tab)`}
          >
            <LinkedInIcon className="text-[#0a66c2] dark:text-[#4c9be8]" />
            LinkedIn profile
            <ArrowUpRight size={15} className="text-faint transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
          </a>
        </div>
      </div>
    </Reveal>
  );
}

export function CreatorsGrid({ creators = CREATORS }) {
  return (
    <div className="mx-auto grid max-w-[900px] gap-6 sm:grid-cols-2 md:gap-8">
      {creators.map((c, i) => <CreatorCard key={c.id} creator={c} index={i} />)}
    </div>
  );
}

/** Project guidance recognition. The phrase is rendered exactly as supplied. */
export function GuidanceSection({ compact = false }) {
  if (compact) {
    return (
      <Reveal className="mx-auto flex max-w-2xl flex-col items-center text-center">
        <span className="h-10 w-px bg-gradient-to-b from-transparent to-ember" aria-hidden="true" />
        <span className="mt-1 size-2 rounded-full border-2 border-ember" aria-hidden="true" />
        <p className="mt-4 font-display text-xl font-medium text-text sm:text-2xl" data-testid="guidance-phrase">{GUIDANCE_PHRASE}</p>
      </Reveal>
    );
  }
  return (
    <section aria-labelledby="guidance-title" className="relative">
      <Reveal className="relative mx-auto max-w-4xl overflow-hidden rounded-[24px] border border-line bg-surface px-6 py-14 text-center sm:px-12 md:py-20">
        <div className="grid-texture pointer-events-none absolute inset-0" aria-hidden="true" />
        <div className="relative">
          <p className="font-mono text-[11px] font-medium uppercase tracking-[0.2em] text-muted">Project guidance</p>
          <div className="mx-auto mt-6 flex items-center justify-center gap-3" aria-hidden="true">
            <motion.span
              className="h-px w-16 bg-gradient-to-r from-transparent to-ember sm:w-24"
              initial={{ scaleX: 0 }} whileInView={{ scaleX: 1 }} viewport={{ once: true }}
              transition={{ duration: 0.9, ease }} style={{ transformOrigin: 'right' }}
            />
            <span className="size-2.5 rotate-45 border-2 border-ember" />
            <motion.span
              className="h-px w-16 bg-gradient-to-l from-transparent to-ember sm:w-24"
              initial={{ scaleX: 0 }} whileInView={{ scaleX: 1 }} viewport={{ once: true }}
              transition={{ duration: 0.9, ease }} style={{ transformOrigin: 'left' }}
            />
          </div>
          <h2 id="guidance-title" className="mx-auto mt-7 max-w-3xl font-display text-[clamp(1.7rem,1.1rem+2.6vw,3.1rem)] font-semibold leading-[1.12] text-balance" data-testid="guidance-phrase">
            {GUIDANCE_PHRASE}
          </h2>
          <p className="mx-auto mt-6 max-w-xl text-muted">
            The creators of Direct Act are grateful for the guidance they received throughout this project.
          </p>
        </div>
      </Reveal>
    </section>
  );
}
