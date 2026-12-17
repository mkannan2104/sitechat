import Link from "next/link";
import { LegalPage } from "@/components/marketing/legal";
import { pageMetadata } from "@/lib/seo";
import { SITE } from "@/lib/site";

export const metadata = pageMetadata({
  title: "Terms of service",
  description: "The terms that apply when you create an account, create chatbots from websites and add SiteChat chatbots to your website.",
  path: "/terms",
});

const TOC = [
  { id: "acceptance", label: "Acceptance" },
  { id: "service", label: "The service" },
  { id: "accounts", label: "Accounts" },
  { id: "acceptable-use", label: "Acceptable use" },
  { id: "your-content", label: "Your content" },
  { id: "ai-answers", label: "AI-generated answers" },
  { id: "limits", label: "Limits & availability" },
  { id: "fees", label: "Fees" },
  { id: "termination", label: "Termination" },
  { id: "disclaimers", label: "Disclaimers" },
  { id: "liability", label: "Limitation of liability" },
  { id: "changes", label: "Changes" },
  { id: "contact", label: "Contact" },
];

export default function TermsPage() {
  return (
    <LegalPage title="Terms of service" lead={`The rules for using ${SITE.name}.`} toc={TOC}>
      <h2 id="acceptance">Acceptance</h2>
      <p>
        These terms govern your use of {SITE.name} (&ldquo;the Service&rdquo;, &ldquo;we&rdquo;, &ldquo;us&rdquo;). By creating an account or using the Service you agree to these terms and to our <Link href="/privacy">privacy policy</Link>.
      </p>

      <h2 id="service">The service</h2>
      <p>
        {SITE.name} learns from the websites you choose and gives you a chatbot that answers questions from that content. You add the chatbot to your website with one line of code. The Service also includes results and automatic updates.
      </p>

      <h2 id="accounts">Accounts</h2>
      <ul>
        <li>You must provide a valid email address and keep your password confidential.</li>
        <li>You are responsible for all activity under your account.</li>
        <li>Tell us promptly if you believe your account has been compromised.</li>
      </ul>

      <h2 id="acceptable-use">Acceptable use</h2>
      <p>You agree not to:</p>
      <ul>
        <li>add websites you do not own or do not have permission to use as the source of a chatbot&apos;s answers;</li>
        <li>use the Service with unlawful content, or content that infringes others&apos; rights;</li>
        <li>try to get around usage limits, the list of websites allowed to show a chatbot, or other security measures;</li>
        <li>interfere with the Service, other accounts or the websites chatbots learn from; or</li>
        <li>use a chatbot to mislead people about who they are talking to.</li>
      </ul>

      <h2 id="your-content">Your content</h2>
      <p>
        You keep all rights to the websites and content you submit. You grant us the limited permission needed to read, store and process that content and to show it in your chatbot&apos;s answers and in your results, solely to provide the Service to you.
      </p>

      <h2 id="ai-answers">AI-generated answers</h2>
      <p>
        Chatbots are designed to answer only from your website&apos;s content and to say when they don&apos;t know. However, AI-generated answers can still be incomplete or wrong, and they are only as accurate as the content on your website. You are responsible for reviewing your chatbot and for the information shown to your visitors. Chatbot answers are not professional advice (for example medical, legal or financial advice).
      </p>

      <h2 id="limits">Limits &amp; availability</h2>
      <p>
        The Service has usage limits, including up to 100 chatbots per account and up to 500 pages per chatbot, and limits on how often requests can be made to keep it running smoothly. We do not guarantee that the Service will always be available or uninterrupted.
      </p>

      <h2 id="fees">Fees</h2>
      <p>The Service is provided free of charge. If that ever changes, we will tell you in advance and you will not be charged without your agreement.</p>

      <h2 id="termination">Termination</h2>
      <p>
        You can stop using the Service and delete your chatbots or account at any time. We may suspend or terminate accounts that break these terms or put the Service or others at risk. When an account is deleted, its chatbots, website content and conversations are removed.
      </p>

      <h2 id="disclaimers">Disclaimers</h2>
      <p>
        The Service is provided &ldquo;as is&rdquo; and &ldquo;as available&rdquo;, without warranties of any kind, express or implied, including fitness for a particular purpose and non-infringement, to the fullest extent permitted by law.
      </p>

      <h2 id="liability">Limitation of liability</h2>
      <p>
        To the fullest extent permitted by law, we will not be liable for any indirect, incidental, special, consequential or punitive damages, or for any loss of data, revenue or profits, arising from your use of the Service or from answers given by your chatbot.
      </p>

      <h2 id="changes">Changes</h2>
      <p>We may update these terms. If changes are significant we will give notice, for example by email. Continuing to use the Service after changes take effect means you accept them.</p>

      <h2 id="contact">Contact</h2>
      <p>Questions about these terms? Reach us through the <Link href="/contact">contact page</Link>.</p>
    </LegalPage>
  );
}
