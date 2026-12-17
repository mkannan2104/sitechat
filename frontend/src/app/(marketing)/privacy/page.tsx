import Link from "next/link";
import { LegalPage } from "@/components/marketing/legal";
import { pageMetadata } from "@/lib/seo";
import { SITE } from "@/lib/site";

export const metadata = pageMetadata({
  title: "Privacy policy",
  description: "How SiteChat handles your account details, the website content your chatbot learns from and conversations with your visitors.",
  path: "/privacy",
});

const TOC = [
  { id: "overview", label: "Overview" },
  { id: "data-we-collect", label: "Information we collect" },
  { id: "how-we-use", label: "How we use information" },
  { id: "ai-processing", label: "How your content is used" },
  { id: "cookies", label: "Cookies & local storage" },
  { id: "sharing", label: "Sharing" },
  { id: "retention", label: "Retention" },
  { id: "security", label: "Security" },
  { id: "your-rights", label: "Your rights" },
  { id: "website-owners", label: "If you add a chatbot to your site" },
  { id: "changes", label: "Changes" },
  { id: "contact", label: "Contact" },
];

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy policy" lead={`How ${SITE.name} collects, uses and protects information.`} toc={TOC}>
      <h2 id="overview">Overview</h2>
      <p>
        {SITE.name} turns a website into an AI chatbot. This policy explains what information {SITE.name} (&ldquo;the Service&rdquo;, &ldquo;we&rdquo;, &ldquo;us&rdquo;) collects, why, and how we protect it. Your website content and your visitors&apos; conversations are not sent to outside AI companies.
      </p>

      <h2 id="data-we-collect">Information we collect</h2>
      <h3>Account holders</h3>
      <ul>
        <li><strong>Account details:</strong> your name, your email address and your password, which is stored in a scrambled form that cannot be read back.</li>
        <li><strong>Chatbot settings:</strong> the website addresses you enter, your settings, guidance and messages, the websites allowed to show your chatbot, your conversion goals and your update schedule.</li>
        <li><strong>Website content:</strong> the public text of the website pages your chatbot learns from, and the information we create from that text so the chatbot can find answers in it.</li>
        <li><strong>Device information:</strong> your internet (IP) address and the type of browser you use, to keep the Service secure and prevent misuse.</li>
      </ul>
      <h3>Visitors who chat with a chatbot on a website</h3>
      <ul>
        <li><strong>Conversations:</strong> the questions asked and the answers given.</li>
        <li><strong>Anonymous visitor ID:</strong> a random ID kept in the visitor&apos;s browser so returning visitors and conversions can be counted. It does not contain the visitor&apos;s name or contact details.</li>
        <li><strong>Context:</strong> the address of the page where the chat took place, the type of browser, and — when the website owner has set up conversion goals — page visits, link clicks and other goals reached by that anonymous visitor ID.</li>
      </ul>
      <h3>Contact form</h3>
      <p>If you use our <Link href="/contact">contact form</Link>, we receive your name, email address, subject and message.</p>

      <h2 id="how-we-use">How we use information</h2>
      <ul>
        <li>To provide the Service: learning from the websites you choose, answering visitors&apos; questions and showing results to chatbot owners.</li>
        <li>To send service emails such as sign-up codes, password resets and alerts about your chatbot.</li>
        <li>To protect the Service, including limiting how many requests can be made and preventing misuse.</li>
        <li>To respond to messages you send us.</li>
      </ul>
      <p>We do not sell personal information and do not use it for advertising.</p>

      <h2 id="ai-processing">How your content is used</h2>
      <p>
        We do not send your website content or your visitors&apos; conversations to outside AI companies. Each chatbot&apos;s content is kept separate and is only used to answer questions for that chatbot.
      </p>

      <h2 id="cookies">Cookies &amp; local storage</h2>
      <ul>
        <li><strong>Sign-in cookie:</strong> when you sign in, a cookie keeps you signed in. It cannot be read by other scripts on the page, is strictly necessary, and is removed when you sign out or it expires.</li>
        <li><strong>Chatbot storage:</strong> the chatbot uses the browser&apos;s storage to keep the anonymous visitor ID and the current conversation, so a chat carries on when the visitor moves to another page.</li>
      </ul>
      <p>We do not use third-party advertising or tracking cookies on this website.</p>

      <h2 id="sharing">Sharing</h2>
      <p>
        Conversations and results for a chatbot are visible to the account that owns that chatbot. Otherwise, we share information only with service providers needed to operate the Service (for example, an email delivery provider used to send service emails), or where required by law.
      </p>

      <h2 id="retention">Retention</h2>
      <p>
        We keep account data while your account is active. Website content is kept for as long as the chatbot exists, and is updated or removed when your chatbot updates after your website changes. Conversations and results are kept so chatbot owners can review them, and are removed when the chatbot or account is deleted.
      </p>

      <h2 id="security">Security</h2>
      <p>
        Passwords are stored in a scrambled form that cannot be read back, sign-in cookies cannot be read by other scripts, and each chatbot&apos;s data is kept separate. No system is perfectly secure, but we take reasonable technical and organisational measures to protect information.
      </p>

      <h2 id="your-rights">Your rights</h2>
      <p>
        Depending on where you live, you may have the right to access, correct, export or delete your personal information, or to object to certain processing. Account holders can update or delete their data from the dashboard. For any other request, <Link href="/contact">contact us</Link>.
      </p>

      <h2 id="website-owners">If you add a chatbot to your website</h2>
      <p>
        If you add a {SITE.name} chatbot to your website, you are responsible for informing your visitors about the chat, for example in your own privacy policy, and for obtaining any consent required by the laws that apply to you.
      </p>

      <h2 id="changes">Changes</h2>
      <p>We may update this policy from time to time. The &ldquo;Last updated&rdquo; date above shows when it last changed.</p>

      <h2 id="contact">Contact</h2>
      <p>Questions about this policy? Reach us through the <Link href="/contact">contact page</Link>.</p>
    </LegalPage>
  );
}
