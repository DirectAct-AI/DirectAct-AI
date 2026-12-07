/** Client-side checks for the Contact form (the server repeats them: see backend/app/api/routes/contact.py). */
export const TOPICS = [
  ['feedback', 'Product feedback'],
  ['technical', 'Technical question'],
  ['collaboration', 'Collaboration request'],
  ['project', 'Question about the project'],
  ['other', 'Something else'],
];

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateContact(v) {
  const e = {};
  if (!v.name.trim()) e.name = 'Please enter your name.';
  else if (v.name.trim().length > 100) e.name = 'Please keep your name under 100 characters.';
  if (!EMAIL_RE.test(v.email.trim())) e.email = 'Please enter a valid email address so we can reply.';
  if (!TOPICS.some(([k]) => k === v.topic)) e.topic = 'Please choose a topic.';
  const m = v.message.trim();
  if (m.length < 10) e.message = 'Please write at least 10 characters.';
  else if (m.length > 4000) e.message = 'Please keep your message under 4,000 characters.';
  return e;
}

