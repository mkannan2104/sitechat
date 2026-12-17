import {
  ChartColumn, CodeXml, Globe, Palette, RefreshCw, ShieldCheck, Sparkles, Users,
} from "lucide-react";
import type { FaqItem } from "./faq";

export const HOME_FEATURES = [
  { icon: Globe, title: "Learns from your website", body: "Paste your website address and SiteChat reads your pages for you. No documents to upload and nothing to write." },
  { icon: ShieldCheck, title: "Answers only from your website", body: "Every answer comes from your own pages and shows where it came from. When the answer isn't on your site, it says so instead of guessing." },
  { icon: Sparkles, title: "Help at any hour", body: "Visitors get clear, friendly answers whenever they ask, without waiting for someone on your team to reply." },
  { icon: CodeXml, title: "One line of code", body: "Copy one line into your website and the chatbot appears. It works on any website and won't change your website's look." },
  { icon: RefreshCw, title: "Keeps itself up to date", body: "Automatic updates every hour, every few hours, daily, weekly, or on the days and time you choose. New, changed and removed pages are picked up for you." },
  { icon: ChartColumn, title: "See what visitors ask", body: "Conversations, visitors, top questions and unanswered questions, plus conversions when a chat leads to a sign-up, booking or purchase." },
  { icon: Palette, title: "Fits your business", body: "Choose your business type, tone of voice, welcome message, colour, name and where the chat button sits on the page." },
  { icon: Users, title: "One account, many websites", body: "Create up to 100 chatbots from one account. Each chatbot only ever uses its own website's content." },
];

/** Plain-language setup steps shown on the How it works page. */
export const SETUP_STEPS = [
  { title: "Create your account", body: "Sign up with your email address and confirm it with the code we send you." },
  { title: "Paste your website address", body: "Enter the address of the website you want your chatbot to know about." },
  { title: "We learn your website", body: "SiteChat reads your pages and learns from them. You can watch the progress, or close the page — we'll email you when it's ready." },
  { title: "Make it yours", body: "Pick a name, welcome message, colour and tone of voice that suit your business." },
  { title: "Try it yourself", body: "Ask it questions from your dashboard. Your test chats aren't counted in your results." },
  { title: "Add it to your website", body: "Copy one line of code into your website, or send it to whoever looks after your site." },
  { title: "You're live", body: "Visitors can now get answers straight from your website, any time of day." },
];

export const HOME_FAQ: FaqItem[] = [
  { q: "What does SiteChat do?", a: "You paste your website address. SiteChat learns from your pages and creates a chatbot that answers your visitors' questions using only what's on your website. You add it to your site with one line of code." },
  { q: "Will the chatbot make things up?", a: "It is designed not to. Answers come only from your own website and include links to the pages they came from. If the answer isn't on your website, it says so with a message you choose instead of guessing." },
  { q: "Is my content kept private?", a: "Yes. Your website content and your visitors' conversations are only used for your own chatbot. They are never used for anyone else's chatbot and are not sold or used for advertising." },
  { q: "Will it work with my website?", a: "Yes. SiteChat works with any public website, whether it was made with a website builder or built by a developer. Adding it takes one line of code." },
  { q: "How does the chatbot stay up to date?", a: "Turn on automatic updates — every hour, every few hours, daily, weekly, or on the days and time you choose. New, changed and removed pages are picked up for you, and you can also update at any time with one click." },
  { q: "How much does it cost?", a: "SiteChat is free to use. There are no paid plans and no per-message fees." },
];
