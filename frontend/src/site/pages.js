/**
 * Public website pages: path, title and description. Used by the navigation, the per-page <head>
 * tags and the build-time sitemap (vite.config.js), so keep it plain data (no JSX).
 */
export const PUBLIC_PAGES = [
  { path: '/', title: 'Direct Act — Say it. Watch it happen.', description: 'Direct Act is an AI agent that carries out tasks on the web in your own Chrome. It plans each step from the live page, shows its work and asks before anything that matters.', priority: '1.0' },
  { path: '/features', title: 'Features — Direct Act', description: 'What Direct Act can do today: natural-language browser tasks in your own Chrome, Human-in-the-Loop approvals, voice and text, task memory, document reading and a careful security model.', priority: '0.9' },
  { path: '/how-it-works', title: 'How it works — Direct Act', description: 'From one sentence to a verified result: how Direct Act understands an instruction, plans, inspects the page, acts, checks the result and asks you when it should.', priority: '0.9' },
  { path: '/about', title: 'About — Direct Act', description: 'Why Direct Act exists, the problem it addresses, how it is built to be careful, and the people who created it.', priority: '0.8' },
  { path: '/creators', title: 'Our creators — Direct Act', description: 'Direct Act was created by Anand Rokade and Mihir Patwardhan, Electronics and Telecommunication Engineering, PICT Pune, under the guidance of Ms. A. R. Bankar.', priority: '0.8' },
  { path: '/security', title: 'Security and trust — Direct Act', description: 'How Direct Act keeps you in control: approvals for consequential actions, no password handling, a private browser connection and a filtered network path.', priority: '0.7' },
  { path: '/faq', title: 'FAQ — Direct Act', description: 'Answers about connecting Chrome, voice, Human-in-the-Loop approvals, task memory and browser security in Direct Act.', priority: '0.7' },
  { path: '/contact', title: 'Contact — Direct Act', description: 'Send feedback, technical questions or collaboration requests to the Direct Act project team.', priority: '0.6' },
  { path: '/privacy', title: 'Privacy policy — Direct Act', description: 'What Direct Act stores, what it sends to AI providers, what it never stores, and the controls you have.', priority: '0.4' },
  { path: '/terms', title: 'Terms of use — Direct Act', description: 'The terms for using the Direct Act project and its browser agent.', priority: '0.4' },
];

export const pageMeta = (path) => PUBLIC_PAGES.find((p) => p.path === path);
