import Link from "next/link";
import { CodeBlock } from "@/components/ui/copy";
import { SAMPLES } from "@/components/marketing/docs-samples";
import { EMBED_SNIPPET } from "@/components/marketing/embed-snippet";
import { JsonLd } from "@/components/marketing/json-ld";
import { PageHero } from "@/components/marketing/sections";
import { absUrl, pageMetadata } from "@/lib/seo";
import { SITE } from "@/lib/site";

const TITLE = "Help guide";
const DESCRIPTION = "How to set up your SiteChat chatbot, add it to your website, make it your own, keep it up to date, track results and fix common problems.";

export const metadata = pageMetadata({ title: TITLE, description: DESCRIPTION, path: "/docs" });

const TOC = [
  { id: "getting-started", label: "Getting started" },
  { id: "embed", label: "Add it to your website", children: [
    { id: "embed-paste", label: "Where to paste it" },
    { id: "embed-wordpress", label: "WordPress" },
    { id: "embed-someone-else", label: "If someone else runs your site" },
  ] },
  { id: "allowed-domains", label: "Choose where it appears" },
  { id: "customization", label: "Make it yours" },
  { id: "schedules", label: "Keeping it up to date" },
  { id: "conversions", label: "Tracking results" },
  { id: "troubleshooting", label: "Troubleshooting" },
  { id: "developers", label: "For your web developer" },
];

const Em = ({ children }: { children: React.ReactNode }) => <span className="font-medium text-ink">{children}</span>;

export default function DocsPage() {
  const ld = [
    {
      "@context": "https://schema.org", "@type": "Article", headline: `${SITE.name} help guide`, description: DESCRIPTION,
      url: absUrl("/docs"), inLanguage: "en", dateModified: "2026-12-17",
      author: { "@type": "Organization", name: SITE.name, url: SITE.url },
      publisher: { "@type": "Organization", name: SITE.name, url: SITE.url },
    },
    {
      "@context": "https://schema.org", "@type": "BreadcrumbList",
      itemListElement: [
        { "@type": "ListItem", position: 1, name: "Home", item: absUrl("/") },
        { "@type": "ListItem", position: 2, name: TITLE, item: absUrl("/docs") },
      ],
    },
  ];

  return (
    <>
      <JsonLd data={ld} />
      <PageHero eyebrow="Help" title="SiteChat help guide"
        lead="Everything you need to set up your chatbot, add it to your website, keep it up to date and see the results." />

      <div className="container-page grid gap-10 py-14 lg:grid-cols-[220px_minmax(0,1fr)] lg:gap-14">
        <aside className="lg:sticky lg:top-24 lg:max-h-[calc(100dvh-7rem)] lg:self-start lg:overflow-y-auto">
          <nav aria-label="Help guide sections" className="rounded-xl border border-line bg-surface p-4 lg:border-0 lg:bg-transparent lg:p-0">
            <p className="mb-3 text-xs font-medium uppercase tracking-wide text-slate-500">On this page</p>
            <ul className="space-y-1 text-sm">
              {TOC.map((t) => (
                <li key={t.id}>
                  <a href={`#${t.id}`} className="block rounded-md px-2 py-1 font-medium text-slate-700 hover:bg-slate-100 hover:text-ink">{t.label}</a>
                  {t.children && (
                    <ul className="ml-2 mt-1 space-y-0.5 border-l border-line pl-2">
                      {t.children.map((c) => (
                        <li key={c.id}><a href={`#${c.id}`} className="block rounded-md px-2 py-1 text-slate-500 hover:bg-slate-100 hover:text-ink">{c.label}</a></li>
                      ))}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          </nav>
        </aside>

        <article className="prose-doc min-w-0 max-w-3xl">
          {/* ------------------------------------------------------------------ */}
          <h2 id="getting-started">Getting started</h2>
          <ol>
            <li><Em>Create an account.</Em> <Link href="/register">Sign up</Link> with your email address and enter the code we send you.</li>
            <li><Em>Create a chatbot.</Em> In your dashboard, choose <em>New chatbot</em> and paste your website&apos;s address (for example <code>https://www.example.com</code>). You can create up to 100 chatbots per account.</li>
            <li><Em>Let it learn your website.</Em> SiteChat reads your pages and learns from them — up to 500 pages per chatbot. You can watch the progress, or close the browser. We&apos;ll email you when your chatbot is ready.</li>
            <li><Em>Try it.</Em> Ask it questions from your dashboard. Your test chats aren&apos;t counted in your results.</li>
            <li><Em>Add it to your website.</Em> Copy your line of code from the dashboard and paste it into your website (see below).</li>
          </ol>
          <p>SiteChat only reads pages that anyone can already see. Pages behind a login are never included.</p>

          {/* ------------------------------------------------------------------ */}
          <h2 id="embed">Add it to your website</h2>
          <p>
            Each chatbot has its own line of code. Your dashboard shows it ready to copy — it looks like this:
          </p>
          <CodeBlock code={EMBED_SNIPPET} label="Your line of code" />
          <p>
            Add it once and the chat button appears on your website. It won&apos;t change your website&apos;s look or slow your pages down.
          </p>

          <h3 id="embed-paste">Where to paste it</h3>
          <ul>
            <li>Most website builders have a place for extra code in their settings, often called <em>Custom code</em>, <em>Footer code</em> or <em>Code injection</em>. Paste the line there so it appears on every page.</li>
            <li>If you edit your website&apos;s pages directly, paste the line just before <code>&lt;/body&gt;</code> near the end of each page, or in the shared footer used by every page.</li>
            <li>Paste it once per page. Only pages that include the line will show the chatbot.</li>
          </ul>

          <h3 id="embed-wordpress">WordPress</h3>
          <ul>
            <li><Em>With a plugin (easiest).</Em> Install a plugin that lets you add code to your site&apos;s footer (for example <em>WPCode</em> or a similar &ldquo;Insert Headers and Footers&rdquo; plugin), then paste the line into its footer box.</li>
            <li><Em>In your theme.</Em> If you or your developer edit your theme, see <a href="#developers">For your web developer</a> below.</li>
          </ul>

          <h3 id="embed-someone-else">If someone else runs your site</h3>
          <p>
            Send the line of code to your web developer or whoever looks after your website, along with a link to the <a href="#developers">For your web developer</a> section of this page. It only takes them a minute.
          </p>

          {/* ------------------------------------------------------------------ */}
          <h2 id="allowed-domains">Choose where it appears</h2>
          <p>
            At first, your chatbot can be shown on any website. To make sure nobody else can put it on theirs, open your chatbot&apos;s settings and add your own website addresses. Once you&apos;ve added at least one, the chatbot only appears on those websites — anywhere else, visitors see &ldquo;This website is not allowed to use this chatbot.&rdquo;
          </p>
          <table>
            <thead><tr><th>What you add</th><th>Where the chatbot can appear</th></tr></thead>
            <tbody>
              <tr><td><code>example.com</code></td><td>Only <code>example.com</code> (not <code>www.example.com</code>)</td></tr>
              <tr><td><code>www.example.com</code></td><td>Only <code>www.example.com</code></td></tr>
              <tr><td><code>*.example.com</code></td><td><code>example.com</code> and every address ending in it, such as <code>www.example.com</code> or <code>shop.example.com</code></td></tr>
            </tbody>
          </table>
          <p>You can add up to 50 websites. You can paste a full address — we keep just the website part. The test chat in your dashboard always works.</p>

          {/* ------------------------------------------------------------------ */}
          <h2 id="customization">Make it yours</h2>
          <ul>
            <li><Em>Business type:</Em> healthcare, ecommerce, education, manufacturing, real estate, finance, software or general.</li>
            <li><Em>Personality, tone of voice and language</Em>, plus your own guidance on how answers should sound.</li>
            <li><Em>Welcome message</Em> shown when the chat opens, and the <Em>reply when it doesn&apos;t know the answer</Em>.</li>
            <li><Em>Look:</Em> colour, name, subtitle, and whether the chat button sits in the bottom-left or bottom-right corner.</li>
            <li><Em>Source links:</Em> choose whether answers show links to the pages they came from.</li>
          </ul>
          <p>Your chatbot only answers from your own website. When it can&apos;t find an answer, it says so with your message, and the question appears under <em>Unanswered questions</em> so you know what to add to your website.</p>

          {/* ------------------------------------------------------------------ */}
          <h2 id="schedules">Keeping it up to date</h2>
          <p>
            Turn on automatic updates and your chatbot keeps up with your website. New, changed and removed pages are picked up for you. You can pause automatic updates or choose <em>Update now</em> at any time, and see a history of past updates.
          </p>
          <table>
            <thead><tr><th>Option</th><th>How often</th></tr></thead>
            <tbody>
              <tr><td>Every 30 minutes</td><td>Twice an hour, for websites that change often</td></tr>
              <tr><td>Every hour</td><td>Once an hour</td></tr>
              <tr><td>Every 6 hours / Every 12 hours</td><td>A few times a day</td></tr>
              <tr><td>Every day</td><td>Once a day</td></tr>
              <tr><td>Every week</td><td>Once a week</td></tr>
              <tr><td>Custom</td><td>On the weekdays you pick, at a time in your own time zone</td></tr>
              <tr><td>Off</td><td>Only when you click “Update now”</td></tr>
            </tbody>
          </table>
          <p>We&apos;ll email you if an update doesn&apos;t go through, so you can check on it.</p>

          {/* ------------------------------------------------------------------ */}
          <h2 id="conversions">Tracking results</h2>
          <p>
            Your dashboard shows conversations, messages, new and returning visitors, top questions and unanswered questions, with daily, weekly and monthly trends.
          </p>
          <p>
            You can also see <em>conversions</em>: when a chat leads to a sign-up, booking or purchase. A conversion is counted when a visitor who chatted reaches one of your goals within 7 days. Set up goals in your chatbot&apos;s settings (up to 20 per chatbot):
          </p>
          <table>
            <thead><tr><th>Goal</th><th>Counts when</th></tr></thead>
            <tbody>
              <tr><td>Page visit</td><td>The visitor opens a page whose address contains the text you set, for example <code>/thank-you</code>. Your line of code must be on that page too.</td></tr>
              <tr><td>Link click</td><td>The visitor clicks a link to one of your pages in a chatbot answer.</td></tr>
              <tr><td>Custom goal</td><td>Your website reports a goal you&apos;ve named, such as &ldquo;signup&rdquo;. Your web developer can set this up — see <a href="#developers">For your web developer</a>.</td></tr>
            </tbody>
          </table>

          {/* ------------------------------------------------------------------ */}
          <h2 id="troubleshooting">Troubleshooting</h2>
          <h3>The chatbot doesn&apos;t appear</h3>
          <ul>
            <li>If you&apos;ve chosen where your chatbot can appear, check that this website is in your list (see <a href="#allowed-domains">Choose where it appears</a>).</li>
            <li>Make sure the line of code is pasted on the page, just before <code>&lt;/body&gt;</code> or in your website builder&apos;s footer code box, and that it was copied in full from your dashboard.</li>
            <li>Some websites block code from other sites. Ask your web developer to allow scripts from <code>{SITE.url}</code>.</li>
          </ul>
          <h3>&ldquo;This website is not allowed to use this chatbot&rdquo;</h3>
          <p>This website isn&apos;t in your chatbot&apos;s list of allowed websites. Remember that <code>example.com</code> and <code>www.example.com</code> count as different addresses — add both, or add <code>*.example.com</code>.</p>
          <h3>&ldquo;This assistant is still being set up&rdquo; or &ldquo;currently offline&rdquo;</h3>
          <p>Your chatbot is still learning your website, or it has been switched off. Check its status in your dashboard.</p>
          <h3>Some pages are missing</h3>
          <ul>
            <li>Pages behind a login can&apos;t be read.</li>
            <li>Pages that aren&apos;t linked from anywhere on your website may be missed. Link to them from your menu or another page.</li>
            <li>Pages your website has set to be hidden from search engines are skipped too.</li>
            <li>Each chatbot learns from up to 500 pages. Check the page limit in your chatbot&apos;s settings.</li>
          </ul>
          <h3>Answers are out of date</h3>
          <p>Choose <em>Update now</em> in your dashboard, or turn on automatic updates so your chatbot keeps up on its own.</p>
          <h3>The chatbot says it doesn&apos;t know</h3>
          <p>That means the answer isn&apos;t on your website — the chatbot won&apos;t guess. Look at <em>Unanswered questions</em> in your dashboard, add the missing information to your website, then update your chatbot.</p>
          <p>Still stuck? <Link href="/contact">Contact us</Link> and include your chatbot&apos;s name and the address of the page you&apos;re looking at.</p>

          {/* ------------------------------------------------------------------ */}
          <h2 id="developers">For your web developer</h2>
          <p>
            This section is for whoever builds or looks after your website. Replace <code>CHATBOT_ID</code> in the examples below with the value from your dashboard — the line of code there already has it filled in. Add it once per page, ideally just before <code>&lt;/body&gt;</code>.
          </p>

          <h3 id="embed-html">HTML</h3>
          <CodeBlock code={SAMPLES.html} label="index.html" />

          <h3 id="embed-php">PHP</h3>
          <p>Add the line to a shared template, usually your footer include, so it appears on every page.</p>
          <CodeBlock code={SAMPLES.php} label="footer.php" />

          <h3 id="embed-wordpress-theme">WordPress theme</h3>
          <p>Paste the line just before <code>&lt;?php wp_footer(); ?&gt;</code> in your child theme&apos;s <code>footer.php</code>, or add it with a <code>wp_footer</code> hook. Use a child theme so theme updates don&apos;t remove it.</p>
          <CodeBlock code={SAMPLES.wordpressPlugin} label="Plugin footer box" />
          <CodeBlock code={SAMPLES.wordpressTheme} label="functions.php (child theme)" />

          <h3 id="embed-react">React</h3>
          <p>The simplest option is to paste the line into <code>index.html</code>. To add it from code instead, add it once from a component that is always on the page:</p>
          <CodeBlock code={SAMPLES.react} label="App.jsx" />

          <h3 id="embed-nextjs">Next.js</h3>
          <p>Use <code>next/script</code> in your root layout so it loads once and stays on every page.</p>
          <CodeBlock code={SAMPLES.nextApp} label="app/layout.tsx" />
          <CodeBlock code={SAMPLES.nextPages} label="pages/_app.tsx" />

          <h3 id="embed-vue">Vue</h3>
          <p>Add the line to <code>index.html</code>, or add it from your root component.</p>
          <CodeBlock code={SAMPLES.vueHtml} label="index.html" />
          <CodeBlock code={SAMPLES.vueMounted} label="App.vue" />

          <h3 id="embed-angular">Angular</h3>
          <p>Add the line to <code>src/index.html</code>, after <code>&lt;app-root&gt;</code>.</p>
          <CodeBlock code={SAMPLES.angular} label="src/index.html" />

          <h3 id="dev-allow">If your website blocks outside scripts</h3>
          <p>If your website only allows scripts from approved sites, allow scripts and connections from <code>{SITE.url}</code>.</p>

          <h3 id="dev-controls">Open or close the chat from your own button</h3>
          <CodeBlock code={SAMPLES.controls} label="JavaScript" />

          <h3 id="dev-goals">Custom goals for conversion tracking</h3>
          <p>Call <code>window.SiteChat.track(&quot;goal-name&quot;)</code> after the visitor completes a goal. The name must match a custom goal set up in the dashboard (capital letters don&apos;t matter), and the chatbot&apos;s line of code must be on the page.</p>
          <CodeBlock code={SAMPLES.track} label="JavaScript" />
          <CodeBlock code={SAMPLES.trackReact} label="With optional chaining" />
        </article>
      </div>
    </>
  );
}
