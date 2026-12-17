import { ArrowRight } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { cn } from "@/lib/cn";

/** Decorative grid + glow used behind page heroes. */
export function HeroBackdrop() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
      <div className="absolute inset-0 bg-[linear-gradient(to_right,rgb(226_232_240/0.6)_1px,transparent_1px),linear-gradient(to_bottom,rgb(226_232_240/0.6)_1px,transparent_1px)] bg-[size:44px_44px] [mask-image:radial-gradient(ellipse_70%_60%_at_50%_0%,#000_40%,transparent_100%)]" />
      <div className="absolute left-1/2 top-[-12rem] h-[28rem] w-[56rem] -translate-x-1/2 rounded-full bg-gradient-to-tr from-brand-100/70 via-brand-50/60 to-slate-50/60 blur-3xl" />
    </div>
  );
}

export function Eyebrow({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <p className={cn("inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white/80 px-3 py-1 text-[13px] font-medium text-brand-700 shadow-card", className)}>
      {children}
    </p>
  );
}

/** Top-of-page hero for inner pages: the page's single h1. */
export function PageHero({ eyebrow, title, lead, children }: { eyebrow?: string; title: React.ReactNode; lead: React.ReactNode; children?: React.ReactNode }) {
  return (
    <section className="relative isolate border-b border-line/70">
      <HeroBackdrop />
      <div className="container-page py-16 text-center sm:py-20">
        {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
        <h1 className="mx-auto mt-5 max-w-3xl text-balance text-4xl font-semibold tracking-tight text-ink sm:text-5xl">{title}</h1>
        <p className="mx-auto mt-5 max-w-2xl text-pretty text-lg leading-8 text-slate-600">{lead}</p>
        {children && <div className="mt-8 flex flex-wrap items-center justify-center gap-3">{children}</div>}
      </div>
    </section>
  );
}

export function SectionHeading({ id, eyebrow, title, lead, align = "center", className }: {
  id?: string; eyebrow?: string; title: React.ReactNode; lead?: React.ReactNode; align?: "center" | "left"; className?: string }) {
  return (
    <div className={cn(align === "center" ? "mx-auto max-w-2xl text-center" : "max-w-2xl", className)}>
      {eyebrow && <p className="text-sm font-medium text-brand-600">{eyebrow}</p>}
      <h2 id={id} className="mt-2 text-balance text-3xl font-semibold tracking-tight text-ink sm:text-4xl">{title}</h2>
      {lead && <p className="mt-4 text-pretty text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">{lead}</p>}
    </div>
  );
}

export function FeatureCard({ icon: Icon, title, children }: { icon: React.ComponentType<{ className?: string }>; title: string; children: React.ReactNode }) {
  return (
    <div className="group relative rounded-2xl border border-line bg-white p-6 shadow-card transition-shadow hover:shadow-pop">
      <div className="grid size-10 place-items-center rounded-lg bg-brand-50 text-brand-600 ring-1 ring-inset ring-brand-100">
        <Icon className="size-5" aria-hidden />
      </div>
      <h3 className="mt-4 text-base font-semibold text-ink">{title}</h3>
      <div className="mt-2 text-sm leading-6 text-slate-600">{children}</div>
    </div>
  );
}

export function CtaBanner({ title = "Turn your website into an assistant today", lead = "Create an account, paste your website address and get a chatbot that answers your visitors using only your website." }: { title?: string; lead?: string }) {
  return (
    <section aria-labelledby="cta-title" className="container-page py-20">
      <div className="relative isolate overflow-hidden rounded-3xl border border-brand-100 bg-brand-50 px-6 py-14 text-center sm:px-12">
        <div aria-hidden className="absolute inset-0 -z-10 bg-[linear-gradient(to_right,rgb(75_84_180/0.05)_1px,transparent_1px),linear-gradient(to_bottom,rgb(75_84_180/0.05)_1px,transparent_1px)] bg-[size:36px_36px]" />
        <h2 id="cta-title" className="mx-auto max-w-2xl text-balance text-3xl font-semibold tracking-tight text-ink sm:text-4xl">{title}</h2>
        <p className="mx-auto mt-4 max-w-xl text-pretty text-base leading-7 text-slate-600">{lead}</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <ButtonLink href="/register" size="lg">
            Create your chatbot <ArrowRight className="size-4" aria-hidden />
          </ButtonLink>
          <ButtonLink href="/docs" size="lg" variant="outline">Visit the help guide</ButtonLink>
        </div>
      </div>
    </section>
  );
}
