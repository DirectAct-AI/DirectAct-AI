import { Link } from 'react-router-dom';
import { Scale } from 'lucide-react';
import { Container, PageHero, Prose } from '../ui.jsx';

const UPDATED = '7 December 2026';

function ReviewNote({ children }) {
  return (
    <div className="mt-8 flex items-start gap-3 rounded-[14px] border border-amber/30 bg-amber-soft p-4 text-sm text-text">
      <Scale size={18} className="mt-0.5 shrink-0 text-amber" aria-hidden="true" />
      <p>{children}</p>
    </div>
  );
}

export function Privacy() {
  return (
    <>
      <PageHero eyebrow="Privacy policy" title="What Direct Act stores, sends and never touches." lead={`Last updated ${UPDATED}. This policy describes how the current version of Direct Act handles data.`} />
      <Container className="py-14 md:py-20">
        <Prose>
          <ReviewNote>This policy was written from the application’s actual behaviour and has not yet been reviewed by a lawyer. It makes no claim of compliance with any specific law or certification. Sections marked “legal review” need professional review before a public launch.</ReviewNote>

          <h2>Who runs Direct Act</h2>
          <p>
            Direct Act is a project created by Anand Rokade and Mihir Patwardhan. It runs as a server application; whoever operates a
            given Direct Act server (for example, on their own computer) controls the data stored on it. <strong>Legal review:</strong> the
            data controller and contact details for a public deployment still need to be named.
          </p>

          <h2>Information stored on the Direct Act server</h2>
          <ul>
            <li><strong>Account:</strong> your name, email address and a hash of your password (never the password itself).</li>
            <li><strong>Sign-in sessions:</strong> a hash of your session token, when it was created and last used, and a short browser description.</li>
            <li><strong>Conversations:</strong> the messages you send and Direct Act’s replies.</li>
            <li><strong>Task memory:</strong> for tasks you ask Direct Act to do: the request, status, sites visited, a resumable checkpoint, a timeline of what was done and verified, your replies and decisions, and text the agent read. Text is redacted before it is stored.</li>
            <li><strong>Files:</strong> documents and downloads a task saves, kept in a per-account, per-task folder.</li>
            <li><strong>Browser settings:</strong> which Chrome profile you authorized (from Chrome’s own profile metadata, such as its name) and the private-network addresses you allowed.</li>
            <li><strong>Contact messages:</strong> the name, email address, topic and message you send through the contact form, with the time. No IP address is stored with it.</li>
            <li><strong>Logs:</strong> an application log and a tamper-evident audit log of agent actions and security decisions, used for security and debugging.</li>
          </ul>

          <h2>What Direct Act never stores</h2>
          <p>
            Passwords for websites, payment-card numbers, CVV, PINs, one-time codes, authentication tokens and cookies. The agent never
            reads, copies or exports your Chrome cookies or saved passwords, and password and card fields on web pages are never read back.
          </p>

          <h2>Information sent to AI providers</h2>
          <p>
            To understand your request and plan each step, Direct Act sends your instruction, relevant conversation and task context, and
            the parts of the current web page needed to decide the next step (such as page text, links, buttons and form fields) to the
            AI provider configured on the server: Google Gemini or OpenAI. Those providers process the data under their own terms and
            privacy policies. Do not ask Direct Act to work with information you are not willing to share with that provider.
          </p>

          <h2>Your browser</h2>
          <p>
            When you connect your own Chrome, Direct Act works in the tab it uses for the task and leaves your other tabs alone. Web
            sites you visit during a task receive the same information they would if you visited them yourself.
          </p>
          <p>
            <strong>Voice:</strong> when you press a speaker button, or when a paused task announces its request, the text being read is sent
            from the Direct Act server to Google’s Gemini API to create the audio. The audio is played once and not saved. If that voice is
            unavailable, your browser’s own speech synthesis may be used instead, labelled “Browser voice”. You can turn voice off in
            Settings. Voice replies use your browser’s speech recognition;
            depending on the browser, audio may be sent to the browser maker’s service to be transcribed (Chrome uses a Google service).
            You can always reply by text instead.
          </p>

          <h2>Cookies and local storage</h2>
          <p>
            Direct Act uses one essential, HttpOnly session cookie to keep you signed in. Your browser’s local storage keeps your theme and
            voice preferences, and session storage remembers that the opening animation has played. There are no advertising cookies,
            analytics or third-party trackers.
          </p>

          <h2>Your controls</h2>
          <ul>
            <li>Search, open, continue and delete individual tasks in History, or delete your entire task history.</li>
            <li>Delete tasks older than a number of days you choose, in Settings.</li>
            <li>Delete conversations, revoke a Chrome profile’s authorization, and sign out of one or all sessions.</li>
            <li>There is no self-service account deletion yet. To ask for your account to be deleted, use the <Link to="/contact">contact page</Link>.</li>
          </ul>

          <h2>Retention</h2>
          <p>
            Stored data is kept until you delete it or it is removed by the retention setting you choose. Sign-in sessions expire after 24
            hours of inactivity or 7 days. <strong>Legal review:</strong> retention periods for logs and contact messages on a public deployment
            still need to be defined.
          </p>

          <h2>Security</h2>
          <p>Safeguards are described on the <Link to="/security">Security</Link> page. No system is perfectly secure.</p>

          <h2>Changes</h2>
          <p>If this policy changes, the date at the top will change with it.</p>
        </Prose>
      </Container>
    </>
  );
}

export function Terms() {
  return (
    <>
      <PageHero eyebrow="Terms of use" title="The terms for using Direct Act." lead={`Last updated ${UPDATED}.`} />
      <Container className="py-14 md:py-20">
        <Prose>
          <ReviewNote>These terms are a plain-language draft based on how Direct Act works. They have not been reviewed by a lawyer, and they do not name a company, because Direct Act is a project rather than a registered business. Get legal review before relying on them for a public service.</ReviewNote>

          <h2>1. What Direct Act is</h2>
          <p>
            Direct Act is an AI agent project that carries out tasks in Google Chrome based on your instructions. It is provided as is,
            as a project, without any guarantee that it will complete a task, that results will be correct, or that it will be available.
          </p>

          <h2>2. Your account</h2>
          <p>Keep your password private. You are responsible for activity in your account. Sign out of sessions you no longer use.</p>

          <h2>3. You are in charge of your tasks</h2>
          <ul>
            <li>Direct Act acts in your browser, with your sign-ins, at your request. You are responsible for the tasks you ask it to do and for the actions you approve.</li>
            <li>Consequential actions such as paying, sending, posting or deleting require your approval. Read what you are approving before you approve it.</li>
            <li>Review important results yourself. AI systems and websites can make mistakes.</li>
          </ul>

          <h2>4. Acceptable use</h2>
          <p>Do not use Direct Act to:</p>
          <ul>
            <li>break the law or the terms of the websites you use it on;</li>
            <li>access accounts, systems or data you are not authorized to access;</li>
            <li>send spam, scrape at harmful volumes, or interfere with other services;</li>
            <li>attempt to bypass CAPTCHAs, security checks or Direct Act’s own safeguards.</li>
          </ul>

          <h2>5. Third-party services</h2>
          <p>
            Direct Act relies on Google Chrome and on an AI provider (Google Gemini or OpenAI) configured by the server operator, and it
            works on third-party websites. Their terms apply to your use of them. Direct Act is not affiliated with, endorsed by or
            sponsored by Google, OpenAI or any website it is used on.
          </p>

          <h2>6. Academic affiliation</h2>
          <p>
            The creators’ academic affiliation with Pune Institute of Computer Technology (PICT), Pune is stated for information only. Direct Act
            is the creators’ project and is not presented as an official product of the institute.
          </p>

          <h2>7. Limitation of liability</h2>
          <p>
            <strong>Legal review:</strong> to the extent the law allows, the Direct Act project and its creators are not liable for losses
            arising from use of the software, including actions you approved. The exact wording depends on the jurisdiction and needs
            professional review.
          </p>

          <h2>8. Changes and contact</h2>
          <p>These terms may change; the date above will change with them. Questions: use the <Link to="/contact">contact page</Link>.</p>
        </Prose>
      </Container>
    </>
  );
}
