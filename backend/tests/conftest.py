"""Shared fixtures. Integration tests use the REAL LLM server, Qdrant, embedding model and Chromium -
nothing is mocked except where a test says so. Test tenants are prefixed 'pytest-' and removed afterwards."""
from __future__ import annotations
import asyncio, shutil, socket, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import httpx, pytest
from chatbot_ai.cli import services as svc
from chatbot_ai.config import ROOT, settings

SITES = {"html": 5200, "react": 5201, "vue": 5202, "next": 5203, "php": 5204}


def _up(port: int) -> bool:
    try:
        return httpx.get(f"http://127.0.0.1:{port}/", timeout=2).status_code < 500
    except Exception:
        return False


@pytest.fixture(scope="session")
def sites():
    """The five framework test sites (static HTML, PHP, React SPA, Vue+Vite SPA, Next.js SSR)."""
    started = False
    if not all(_up(p) for p in SITES.values()):
        subprocess.run([str(ROOT / "scripts/testsites.sh"), "start"], check=True)
        started = True
        for _ in range(60):
            if all(_up(p) for p in SITES.values()):
                break
            time.sleep(1)
    missing = [n for n, p in SITES.items() if not _up(p)]
    if missing:
        pytest.skip(f"test sites not reachable: {missing}")
    yield {n: f"http://127.0.0.1:{p}" for n, p in SITES.items()}
    if started:
        subprocess.run([str(ROOT / "scripts/testsites.sh"), "stop"])


@pytest.fixture(scope="session")
def services():
    """LLM server + Qdrant + API. Started if needed, and stopped again only if THIS fixture started them."""
    started = []
    for name, fn, ok in (("qdrant", svc.start_qdrant, svc.qdrant_ok), ("inference", svc.start_inference, svc.inference_ok), ("api", svc.start_api, svc.api_ok)):
        was = ok()
        try:
            fn()
        except Exception as e:
            pytest.skip(f"{name} unavailable: {e}")
        if not was:
            started.append(name)
    yield
    for n in started:
        if n in ("api", "inference"):
            svc.stop(n)


def purge_tenant(tenant: str):
    from chatbot_ai.vectorstore.store import VectorStore
    from qdrant_client import models as qm
    try:
        s = VectorStore()
        if s.client.collection_exists(s.collection):
            s.client.delete(s.collection, points_selector=qm.FilterSelector(filter=qm.Filter(must=[
                qm.FieldCondition(key="tenant_id", match=qm.MatchValue(value=tenant))])))
    except Exception:
        pass
    shutil.rmtree(settings.tenant_dir(tenant), ignore_errors=True)


# ---------------------------------------------------------------- a deliberately nasty in-process website
class _Mini(BaseHTTPRequestHandler):
    hits: dict = {}
    PAGE = ("<!doctype html><html><head><title>{t}</title>{extra}</head><body><nav><a href='/'>Home</a></nav>"
            "<main><h1>{t}</h1><p>{body}</p>{links}</main><footer>footer junk</footer></body></html>")

    def log_message(self, *a):  # silence
        pass

    def _send(self, code, body, ctype="text/html", headers=None):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0]
        _Mini.hits[self.path] = _Mini.hits.get(self.path, 0) + 1
        host = f"http://127.0.0.1:{self.server.server_port}"
        L = lambda *hs: "".join(f"<a href='{h}'>{h}</a> " for h in hs)
        body = "Quokka facts: the quokka is a small marsupial found on Rottnest Island. " * 3
        if p == "/robots.txt":
            return self._send(200, "User-agent: *\nDisallow: /secret\nCrawl-delay: 0.3\n", "text/plain")
        if p == "/":
            return self._send(200, self.PAGE.format(t="Home", extra="", body=body + " Welcome to the mini site.",
                              links=L("/a", "/b", "/flaky", "/old", "/missing", "/secret/x", "/file.pdf", "https://example.org/ext", "/canon?utm_source=z", "/p?page=2")))
        if p in ("/a", "/b"):     # identical bodies on different URLs -> content duplicates
            return self._send(200, self.PAGE.format(t="Same page", extra="", body=body + " identical body.", links=""))
        if p == "/flaky":         # 503 twice, then ok -> retry logic
            if _Mini.hits[self.path] <= 2:
                return self._send(503, "busy", headers={"Retry-After": "0"})
            return self._send(200, self.PAGE.format(t="Flaky", extra="", body="Recovered after retries. " * 6, links=""))
        if p == "/old":
            return self._send(301, "", headers={"Location": "/new"})
        if p == "/new":
            return self._send(200, self.PAGE.format(t="New location", extra="", body="Redirect target page content. " * 6, links=L("/deep1")))
        if p == "/deep1":
            return self._send(200, self.PAGE.format(t="Deep one", extra="", body="Level two content here. " * 6, links=L("/deep2")))
        if p == "/deep2":
            return self._send(200, self.PAGE.format(t="Deep two", extra="", body="Level three content here. " * 6, links=L("/deep3")))
        if p == "/deep3":
            return self._send(200, self.PAGE.format(t="Deep three", extra="", body="Level four content here. " * 6, links=""))
        if p == "/canon":
            return self._send(200, self.PAGE.format(t="Canonical", extra=f"<link rel='canonical' href='{host}/canon'>", body="Canonical page body text. " * 6, links=""))
        if p == "/p":
            n = self.path.split("page=")[-1] if "page=" in self.path else "1"
            return self._send(200, self.PAGE.format(t=f"Paged {n}", extra=f"<link rel='next' href='{host}/p?page=3'>", body=f"Paged list page number {n} body. " * 6, links=""))
        if p == "/secret/x":
            return self._send(200, self.PAGE.format(t="Secret", extra="", body="should never be crawled " * 6, links=""))
        if p == "/file.pdf":
            return self._send(200, b"%PDF-1.4", "application/pdf")
        return self._send(404, "nope")


@pytest.fixture()
def mini_site():
    _Mini.hits = {}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Mini)
    t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture()
def tenant_name(request):
    name = "pytest-" + request.node.name.replace("[", "-").replace("]", "").replace("_", "-")[:40]
    purge_tenant(name)
    yield name
    purge_tenant(name)


# ---------------------------------------------------------------- two fully built tenants (real crawl -> LLM process -> embed -> Qdrant)
@pytest.fixture(scope="session")
def kb(sites, services):
    from chatbot_ai.chatbots.config import ChatbotConfig, save
    from chatbot_ai.crawler.engine import CrawlConfig, Crawler
    from chatbot_ai.processing.processor import process_tenant
    from chatbot_ai.vectorstore.indexer import index_tenant
    spec = {"pytest-solar": (sites["html"], "Brightwave Solar", "saas"),
            "pytest-dental": (sites["php"], "Cedar Valley Dental", "healthcare")}
    for t, (url, company, industry) in spec.items():
        purge_tenant(t)
        asyncio.run(Crawler(url, t, CrawlConfig(delay=0, use_browser=False)).run())
        save(ChatbotConfig(tenant_id=t, company_name=company, industry=industry, personality="friendly"), overwrite=True)
        asyncio.run(process_tenant(t))
        index_tenant(t, "default")
    yield {"solar": "pytest-solar", "dental": "pytest-dental"}
    for t in spec:
        purge_tenant(t)
