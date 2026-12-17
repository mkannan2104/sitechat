"""Level-2 extraction: headless Chromium via Playwright. Never solves/evades CAPTCHAs or auth walls."""
from __future__ import annotations
import asyncio, logging
from dataclasses import dataclass, field
from .urls import normalize

log = logging.getLogger("chatbot_ai.crawler.render")

LOAD_MORE = ["load more", "show more", "view more", "see more", "more results", "older posts"]
INIT_JS = """
(() => { window.__navs = new Set();
  for (const k of ['pushState','replaceState']) { const o = history[k];
    history[k] = function(s,t,u){ try{ if(u) window.__navs.add(new URL(u, location.href).href) }catch(e){}; return o.apply(this, arguments) } } })();
"""


@dataclass
class Rendered:
    html: str
    final_url: str
    status: int | None
    extra_links: list[str] = field(default_factory=list)   # from client-side navigations triggered by interaction
    waited_ms: int = 0


class Renderer:
    def __init__(self, user_agent: str, max_pages: int = 2, timeout: float = 25.0):
        self.ua, self.timeout = user_agent, timeout
        self.sem = asyncio.Semaphore(max_pages)
        self._pw = self._browser = self._ctx = None
        self._lock = asyncio.Lock()

    async def _ensure(self):
        async with self._lock:
            if self._browser:
                return
            from playwright.async_api import async_playwright
            self._pw = await async_playwright().start()
            self._browser = await self._pw.chromium.launch(headless=True)
            self._ctx = await self._browser.new_context(user_agent=self.ua, java_script_enabled=True)

            async def block(route):
                if route.request.resource_type in ("image", "media", "font"):
                    await route.abort()
                else:
                    await route.continue_()
            await self._ctx.route("**/*", block)
            await self._ctx.add_init_script(INIT_JS)

    async def close(self):
        if self._browser:
            await self._browser.close()
            await self._pw.stop()
            self._browser = self._pw = self._ctx = None

    async def render(self, url: str, interact: bool = True) -> Rendered:
        await self._ensure()
        async with self.sem:
            page = await self._ctx.new_page()
            try:
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout * 1000)
                status = resp.status if resp else None
                try:
                    await page.wait_for_load_state("networkidle", timeout=6000)
                except Exception:
                    pass
                waited = await self._wait_stable(page)
                await self._scroll(page)
                extra: list[str] = []
                if interact:
                    extra = await self._interact(page, url)
                    waited += await self._wait_stable(page, max_ms=1500)
                html = await page.content()
                return Rendered(html=html, final_url=page.url, status=status, extra_links=extra, waited_ms=waited)
            finally:
                await page.close()

    async def _wait_stable(self, page, max_ms: int = 6000) -> int:
        """Wait until visible text length stops changing (hydration / fetch-then-render finished)."""
        last, stable, t = -1, 0, 0
        while t < max_ms:
            try:
                n = await page.evaluate("document.body ? document.body.innerText.length : 0")
            except Exception:
                n = -2
            if n == last and n > 0:
                stable += 1
                if stable >= 2:
                    break
            else:
                stable = 0
            last = n
            await page.wait_for_timeout(250); t += 250
        return t

    async def _scroll(self, page):
        try:
            await page.evaluate("""async () => { let h = 0;
              for (let i = 0; i < 12; i++) { window.scrollTo(0, document.body.scrollHeight);
                await new Promise(r => setTimeout(r, 150));
                if (document.body.scrollHeight === h) break; h = document.body.scrollHeight; }
              window.scrollTo(0, 0); }""")
        except Exception:
            pass

    async def _interact(self, page, start_url: str) -> list[str]:
        """Click 'load more' style buttons, and a few plain buttons to reveal client-side routes."""
        found: set[str] = set()
        try:
            for label in LOAD_MORE:
                for _ in range(3):
                    loc = page.get_by_role("button", name=label, exact=False).first
                    if await loc.count() == 0 or not await loc.is_visible():
                        break
                    await loc.click(timeout=2000)
                    await page.wait_for_timeout(500)
            btns = page.locator("main button:not([type=submit]), [role=button]:not(nav *)")
            n = min(await btns.count(), 4)
            for i in range(n):
                b = btns.nth(i)
                try:
                    if not await b.is_visible():
                        continue
                    before = page.url
                    await b.click(timeout=1500, no_wait_after=True)
                    await page.wait_for_timeout(400)
                    if page.url != before:
                        u = normalize(page.url)
                        if u: found.add(u)
                        await page.goto(start_url, wait_until="domcontentloaded", timeout=self.timeout * 1000)
                        await self._wait_stable(page, 2500)
                except Exception:
                    continue
            navs = await page.evaluate("Array.from(window.__navs || [])")
            for u in navs:
                nu = normalize(u)
                if nu: found.add(nu)
        except Exception as e:
            log.debug("interaction failed on %s: %s", start_url, e)
        return sorted(found)
