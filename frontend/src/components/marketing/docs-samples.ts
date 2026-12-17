import { SITE } from "@/lib/site";

const U = SITE.url;
const TAG = `<script src="${U}/widget.js" data-chatbot-id="CHATBOT_ID" async></script>`;

export const SAMPLES = {
  html: `<!doctype html>
<html lang="en">
  <head>…</head>
  <body>
    …your page…

    <!-- SiteChat widget -->
    ${TAG}
  </body>
</html>`,

  php: `<?php // footer.php (or any template included on every page) ?>
    <footer>…</footer>

    <!-- SiteChat widget -->
    ${TAG}
  </body>
</html>`,

  wordpressPlugin: `<!-- Paste into the "Footer" box of your header/footer code plugin -->
${TAG}`,

  wordpressTheme: `<?php
// In your child theme's functions.php
add_action('wp_footer', function () {
    echo '<script src="${U}/widget.js" data-chatbot-id="CHATBOT_ID" async></script>';
});`,

  react: `// src/App.jsx (or any component that is always mounted)
import { useEffect } from "react";

export default function App() {
  useEffect(() => {
    if (document.querySelector("script[data-chatbot-id]")) return; // load once
    const s = document.createElement("script");
    s.src = "${U}/widget.js";
    s.async = true;
    s.dataset.chatbotId = "CHATBOT_ID";
    document.body.appendChild(s);
  }, []);

  return <YourRoutes />;
}`,

  nextApp: `// app/layout.tsx  (App Router)
import Script from "next/script";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        {children}
        <Script
          src="${U}/widget.js"
          data-chatbot-id="CHATBOT_ID"
          strategy="afterInteractive"
        />
      </body>
    </html>
  );
}`,

  nextPages: `// pages/_app.tsx  (Pages Router)
import type { AppProps } from "next/app";
import Script from "next/script";

export default function MyApp({ Component, pageProps }: AppProps) {
  return (
    <>
      <Component {...pageProps} />
      <Script src="${U}/widget.js" data-chatbot-id="CHATBOT_ID" strategy="afterInteractive" />
    </>
  );
}`,

  vueHtml: `<!-- index.html (Vite / Vue CLI) — before </body> -->
<div id="app"></div>
<script type="module" src="/src/main.js"></script>
${TAG}`,

  vueMounted: `<!-- App.vue — alternative: inject at runtime -->
<script setup>
import { onMounted } from "vue";

onMounted(() => {
  if (document.querySelector("script[data-chatbot-id]")) return;
  const s = document.createElement("script");
  s.src = "${U}/widget.js";
  s.async = true;
  s.dataset.chatbotId = "CHATBOT_ID";
  document.body.appendChild(s);
});
</script>`,

  angular: `<!-- src/index.html -->
<body>
  <app-root></app-root>

  <!-- SiteChat widget -->
  ${TAG}
</body>`,

  track: `// Count a conversion after the visitor completes a goal
if (window.SiteChat) {
  window.SiteChat.track("signup");
}`,

  trackReact: `function onCheckoutComplete() {
  // ...your logic
  window.SiteChat?.track("purchase");
}`,

  controls: `// Open, close or toggle the chat from your own button or link
window.SiteChat?.open();
window.SiteChat?.close();
window.SiteChat?.toggle();`,
};
