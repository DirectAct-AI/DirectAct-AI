/**
 * Single source of truth for the facts the public website states about people and the project.
 * Everything here was supplied by the project team. Do not add titles, biographies, achievements
 * or institutional claims that were not supplied and verified (see .directact/BRAND_CONTENT_REFERENCE.md).
 */

export const SITE = {
  name: 'Direct Act',
  tagline: 'Say it. Watch it happen.',
  description:
    'Direct Act is an AI agent that carries out tasks on the web for you, in your own Chrome. It plans each step from the live page, shows its work, and asks before anything that matters.',
};

export const INSTITUTION = {
  name: 'Pune Institute of Computer Technology (PICT), Pune',
  short: 'PICT, Pune',
  department: 'Electronics and Telecommunication Engineering (E&TC Engineering)',
};

export const CREATORS = [
  {
    id: 'anand-rokade',
    name: 'Anand Rokade',
    role: 'Project Creator',
    linkedin: 'https://www.linkedin.com/in/anandarokade',
    photo: '/assets/team/anand-rokade.webp',
    photoSmall: '/assets/team/anand-rokade-480.webp',
    width: 960,
    height: 960,
    // Square studio portrait on black; keep the face in the upper-middle of a 4:5 frame.
    position: '50% 30%',
    alt: 'Portrait of Anand Rokade in a black suit and tie against a white background',
    tone: 'dark',
  },
  {
    id: 'mihir-patwardhan',
    name: 'Mihir Patwardhan',
    role: 'Project Creator',
    linkedin: 'https://www.linkedin.com/in/mihir-patwardhan-838517302',
    photo: '/assets/team/mihir-patwardhan.webp',
    photoSmall: '/assets/team/mihir-patwardhan-480.webp',
    width: 960,
    height: 960,
    // Square studio portrait on white; keep the face in the upper-middle of a 4:5 frame.
    position: '50% 30%',
    alt: 'Portrait of Mihir Patwardhan wearing glasses and a dark suit against a white background',
    tone: 'light',
  },
];

/** Must appear exactly as written. */
export const GUIDANCE_PHRASE = "Under the Guidance of Ms. A. R. Bankar Ma'am";
