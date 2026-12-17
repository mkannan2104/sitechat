"use client";
import { useBot } from "@/components/app/bot-context";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { CodeBlock } from "@/components/ui/copy";
import { Alert } from "@/components/ui/feedback";
import { cn } from "@/lib/cn";
import { useState } from "react";

const PLATFORMS = ["HTML / PHP", "WordPress", "React", "Next.js", "Vue", "Angular"] as const;

export default function IntegrationTab() {
  const { bot } = useBot();
  const [tab, setTab] = useState<(typeof PLATFORMS)[number]>("HTML / PHP");
  const { snippet, widget_url } = bot.integration;
  const id = bot.id;
  const code: Record<(typeof PLATFORMS)[number], { lang: string; code: string; note: string }> = {
    "HTML / PHP": { lang: "HTML", code: snippet, note: "Paste the code into your website's footer so it appears on every page — just before the closing </body> line. If your site shares one footer file, paste it there once." },
    WordPress: { lang: "HTML", code: snippet, note: "Easiest: install a “header and footer code” plugin, then paste the code into its footer box and save. Or go to Appearance → Theme File Editor → footer.php and paste it just before </body>." },
    React: { lang: "TSX", code: `import { useEffect } from "react";\n\nexport function SiteChat() {\n  useEffect(() => {\n    if (document.querySelector('script[data-chatbot-id="${id}"]')) return;\n    const s = document.createElement("script");\n    s.src = "${widget_url}";\n    s.async = true;\n    s.dataset.chatbotId = "${id}";\n    document.body.appendChild(s);\n  }, []);\n  return null;\n}\n// Render <SiteChat /> once, e.g. in App.tsx`, note: "Send this to your web developer. They add it once to the main part of the site and the chat appears on every page." },
    "Next.js": { lang: "TSX", code: `// app/layout.tsx\nimport Script from "next/script";\n\nexport default function RootLayout({ children }: { children: React.ReactNode }) {\n  return (\n    <html lang="en">\n      <body>\n        {children}\n        <Script src="${widget_url}" data-chatbot-id="${id}" strategy="afterInteractive" />\n      </body>\n    </html>\n  );\n}`, note: "Send this to your web developer. They add it to the main layout file so the chat appears on every page." },
    Vue: { lang: "HTML", code: `<!-- index.html (Vite / Vue CLI) -->\n<body>\n  <div id="app"></div>\n  <script type="module" src="/src/main.ts"></script>\n  ${snippet}\n</body>`, note: "Send this to your web developer. They paste the code into the site's main index.html file." },
    Angular: { lang: "HTML", code: `<!-- src/index.html -->\n<body>\n  <app-root></app-root>\n  ${snippet}\n</body>`, note: "Send this to your web developer. They paste the code into the site's main index.html file." },
  };
  return (
    <div className="space-y-6">
      {bot.build_status !== "ready" && <Alert tone="info">Your chatbot starts answering as soon as it&apos;s ready. You can already add the code to your website.</Alert>}
      <Card>
        <CardHeader title="Add to your website" description="Copy this one line of code and paste it into your website. It won't change your website's look." />
        <CardBody className="space-y-4">
          <CodeBlock code={snippet} label="Your code" />
          <p className="text-sm text-slate-600">Where to paste it:</p>
          <div className="-mx-1 flex gap-1 overflow-x-auto px-1" role="tablist" aria-label="Website type">
            {PLATFORMS.map((p) => <button key={p} role="tab" aria-selected={tab === p} onClick={() => setTab(p)}
              className={cn("h-8 shrink-0 rounded-md px-3 text-[13px] font-medium", tab === p ? "bg-white text-ink shadow-sm ring-1 ring-line" : "text-slate-600 hover:bg-slate-100")}>{p}</button>)}
          </div>
          <p className="text-sm text-slate-600">{code[tab].note}</p>
          <CodeBlock code={code[tab].code} label="Code" />
        </CardBody>
      </Card>
      <Card>
        <details className="group">
          <summary className="cursor-pointer list-none px-5 py-4 text-sm font-medium text-ink hover:bg-slate-50/60">For your web developer <span className="font-normal text-muted">— optional extras</span></summary>
          <CardBody className="space-y-3 border-t border-line text-sm text-slate-600">
            <p>To count a goal like a sign-up, purchase or booking (see Settings → Goals → “Your website reports an action”), add this line where the action happens:</p>
            <CodeBlock code={`window.SiteChat && window.SiteChat.track("signup");`} label="Code" />
            <p>To open or close the chat from your own button:</p>
            <CodeBlock code={`window.SiteChat.open();\nwindow.SiteChat.close();\nwindow.SiteChat.toggle();`} label="Code" />
          </CardBody>
        </details>
      </Card>
    </div>
  );
}
