import { CreatorsGrid, GuidanceSection } from '../People.jsx';
import { INSTITUTION } from '../content.js';
import { Container, CtaBand, PageHero, Reveal } from '../ui.jsx';

export default function Creators() {
  return (
    <>
      <PageHero
        eyebrow="Our creators"
        title="Meet the people who built Direct Act."
        lead={`Direct Act was created by Anand Rokade and Mihir Patwardhan. Academic affiliation: ${INSTITUTION.department}, ${INSTITUTION.name}.`}
      />

      <section>
        <Container className="py-16 md:py-24">
          <CreatorsGrid />
        </Container>
      </section>

      <section id="guidance" className="scroll-mt-20 border-t border-line bg-surface/40">
        <Container className="py-16 md:py-24">
          <GuidanceSection />
        </Container>
      </section>

      <section className="border-t border-line">
        <Container className="py-12">
          <Reveal className="mx-auto max-w-3xl text-center text-sm leading-relaxed text-faint">
            {INSTITUTION.name} is named here as the creators’ academic affiliation. Direct Act is the creators’ project; this
            website does not speak for the institute.
          </Reveal>
        </Container>
      </section>

      <CtaBand title="See what they built." lead="Try Direct Act in your own Chrome." />
    </>
  );
}
