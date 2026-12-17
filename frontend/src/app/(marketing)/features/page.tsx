import {
  Bell, Bot, ChartColumn, Clock, CodeXml, FileText, Globe, History, Layers, LayoutTemplate, Lock,
  MessagesSquare, MousePointerClick, Palette, Puzzle, RefreshCw, Search, ShieldCheck, Target, Timer, Users,
} from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { CtaBanner, PageHero, SectionHeading } from "@/components/marketing/sections";
import { pageMetadata } from "@/lib/seo";

export const metadata = pageMetadata({
  title: "Features",
  description: "A chatbot that learns your website, answers only from your pages with links to its sources, installs with one line of code, keeps itself up to date and shows you what visitors ask.",
  path: "/features",
});

type Item = { icon: React.ComponentType<{ className?: string }>; title: string; body: string };
const GROUPS: { id: string; eyebrow: string; title: string; lead: string; items: Item[] }[] = [
  {
    id: "learning", eyebrow: "Setup", title: "Learns your website for you",
    lead: "Paste your website address. SiteChat takes it from there.",
    items: [
      { icon: Search, title: "Finds your pages", body: "SiteChat reads your website and learns from up to 500 pages per chatbot. Nothing to upload, nothing to write." },
      { icon: Globe, title: "Works with any website", body: "Whether your site was made with a website builder or built by a developer, SiteChat can learn from it." },
      { icon: Lock, title: "Public pages only", body: "It only reads the pages anyone can already see. Pages behind a login stay private." },
      { icon: Bell, title: "We'll tell you when it's ready", body: "Watch the progress as it happens, or close the browser. We'll email you when your chatbot is ready." },
    ],
  },
  {
    id: "answers", eyebrow: "Answers", title: "Answers you can trust",
    lead: "Your chatbot only uses what's on your website.",
    items: [
      { icon: FileText, title: "Shows where each answer came from", body: "Answers link to the pages they came from, so visitors can check and read more." },
      { icon: MessagesSquare, title: "Says so when it doesn't know", body: "If your website doesn't have the answer, the chatbot says so with a message you choose. No made-up facts." },
      { icon: Layers, title: "Ask in their own words", body: "Visitors type questions the way they'd ask a person — no menus or special phrasing needed." },
      { icon: Users, title: "Each chatbot keeps to its own website", body: "Every chatbot only uses its own website's content. One chatbot never answers with another's." },
    ],
  },
  {
    id: "widget", eyebrow: "On your website", title: "Add it to your website with one line",
    lead: "A chat button that stays out of your way until visitors need it.",
    items: [
      { icon: CodeXml, title: "One line of code", body: "Copy one line into your website. It won't slow your pages down." },
      { icon: Puzzle, title: "Won't change your website's look", body: "The chatbot keeps its own style, so your website looks exactly the same as before." },
      { icon: Timer, title: "Quick replies", body: "Answers appear as they're written, so visitors aren't left waiting." },
      { icon: ShieldCheck, title: "Choose where it appears", body: "Choose which websites can show your chatbot, so nobody else can put it on theirs." },
      { icon: Palette, title: "Your brand", body: "Choose the colour, name and whether the chat button sits in the bottom-left or bottom-right corner." },
      { icon: LayoutTemplate, title: "Works everywhere", body: "Works on any website, from a simple page to a large site built by a developer." },
    ],
  },
  {
    id: "updates", eyebrow: "Updates", title: "Always up to date with your website",
    lead: "When your website changes, your chatbot keeps up.",
    items: [
      { icon: Clock, title: "Automatic updates", body: "Every hour, every few hours, daily, weekly, or on the days and time you choose. You can also update now with one click." },
      { icon: RefreshCw, title: "Only what changed", body: "New, changed and removed pages are picked up for you, so answers stay current." },
      { icon: History, title: "Update history", body: "See when each update ran and what changed." },
      { icon: Bell, title: "Email alerts", body: "We email you when your chatbot is ready, and if an update doesn't go through." },
    ],
  },
  {
    id: "analytics", eyebrow: "Results", title: "Learn what your visitors really want to know",
    lead: "Turn conversations into insight — and into a list of things to add to your website.",
    items: [
      { icon: ChartColumn, title: "Conversations & visitors", body: "See conversations, messages, new and returning visitors, with daily, weekly and monthly trends." },
      { icon: Target, title: "Conversions", body: "See when a chat leads to a sign-up, booking or purchase — for example when a visitor reaches your thank-you page or clicks a link in an answer." },
      { icon: MousePointerClick, title: "Top questions", body: "See what people ask most often, in their own words." },
      { icon: Search, title: "Unanswered questions", body: "Questions your website couldn't answer are collected, so you know what to add." },
    ],
  },
  {
    id: "customise", eyebrow: "Customisation", title: "A personality that fits your business",
    lead: "Change how your chatbot speaks — no technical skills needed.",
    items: [
      { icon: Bot, title: "Your type of business", body: "Healthcare, ecommerce, education, manufacturing, real estate, finance, software or general." },
      { icon: MessagesSquare, title: "Tone of voice & language", body: "Choose a personality, tone and language, and add your own guidance on how answers should sound." },
      { icon: FileText, title: "Your own messages", body: "Write the welcome visitors see first and the reply used when it doesn't know the answer." },
      { icon: Layers, title: "Up to 100 chatbots", body: "Create a separate chatbot for each website or brand you look after, all from one account." },
    ],
  },
];

export default function FeaturesPage() {
  return (
    <>
      <PageHero eyebrow="Features" title="Everything you need for a chatbot you can trust"
        lead="SiteChat learns from your website and gives you a friendly assistant that answers your visitors using only your own pages.">
        <ButtonLink href="/register" size="lg">Create your chatbot</ButtonLink>
        <ButtonLink href="/docs" size="lg" variant="outline">Visit the help guide</ButtonLink>
      </PageHero>

      <nav aria-label="Feature categories" className="sticky top-16 z-30 border-b border-line bg-white/90 backdrop-blur">
        <ul className="container-page flex gap-1 overflow-x-auto py-2 text-sm [scrollbar-width:none]">
          {GROUPS.map((g) => (
            <li key={g.id}><a href={`#${g.id}`} className="block whitespace-nowrap rounded-md px-3 py-1.5 font-medium text-slate-600 hover:bg-slate-100 hover:text-ink">{g.eyebrow}</a></li>
          ))}
        </ul>
      </nav>

      {GROUPS.map((g, i) => (
        <section key={g.id} id={g.id} aria-labelledby={`${g.id}-title`} className={i % 2 ? "scroll-mt-28 bg-surface py-20" : "scroll-mt-28 py-20"}>
          <div className="container-page grid gap-10 lg:grid-cols-[1fr_2fr]">
            <SectionHeading id={`${g.id}-title`} align="left" eyebrow={g.eyebrow} title={g.title} lead={g.lead} />
            <div className="grid gap-x-8 gap-y-8 sm:grid-cols-2">
              {g.items.map((it) => (
                <div key={it.title} className="flex gap-4">
                  <div className="grid size-10 shrink-0 place-items-center rounded-lg bg-white text-brand-600 shadow-card ring-1 ring-line">
                    <it.icon className="size-5" aria-hidden />
                  </div>
                  <div>
                    <h3 className="font-semibold text-ink">{it.title}</h3>
                    <p className="mt-1 text-sm leading-6 text-slate-600">{it.body}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      ))}

      <CtaBanner />
    </>
  );
}
