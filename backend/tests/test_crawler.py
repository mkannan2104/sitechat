"""Crawler: unit behaviour on a hostile mini-site + real framework sites (static, PHP, React, Vue/Vite, Next SSR)."""
import asyncio, json, time
import pytest
from chatbot_ai.config import settings
from chatbot_ai.crawler.engine import CrawlConfig, Crawler
from chatbot_ai.crawler.extract import extract
from chatbot_ai.crawler.urls import is_pagination, normalize, same_site


def run(url, tenant, **kw):
    cfg = CrawlConfig(delay=0.0, max_pages=60, **kw)
    return asyncio.run(Crawler(url, tenant, cfg).run())


def urls(rep, outcome=None):
    return {p["url"].split("//", 1)[1].split("/", 1)[1] if "//" in p["url"] else p["url"] for p in rep["pages"] if outcome is None or p["outcome"] == outcome}


# ------------------------------------------------------------------ url normalisation
def test_normalize_dedupes_tracking_fragments_and_index():
    n = normalize
    assert n("HTTP://Example.com:80/a/?utm_source=x&b=2&a=1#frag") == "http://example.com/a?a=1&b=2"
    assert n("http://x.com/index.html") == n("http://x.com/") == "http://x.com/"
    assert n("/rel", "http://x.com/dir/") == "http://x.com/rel"
    assert n("mailto:a@b.c") is None and n("javascript:void(0)") is None


def test_scope_and_pagination_detection():
    assert same_site("http://www.a.com/x", "https://a.com/y")
    assert not same_site("http://evil.com", "http://a.com")
    assert is_pagination("http://a.com/blog?page=2") and is_pagination("http://a.com/blog/page/3")
    assert not is_pagination("http://a.com/?page=services")      # non-numeric: a route, not pagination


# ------------------------------------------------------------------ content extraction
def test_extraction_removes_chrome_keeps_structure():
    html = """<html lang="en"><head><title>T</title><meta name="description" content="D"></head><body>
    <header><nav><a href="/x">NAVLINK</a></nav></header>
    <div class="cookie-banner">ACCEPT COOKIES</div><aside class="ad">BUY NOW</aside>
    <main><h1>Pricing</h1><p>We charge fees.</p><ul><li>Basic $5</li><li>Pro $9</li></ul>
    <table><tr><th>Plan</th><th>Seats</th></tr><tr><td>Basic</td><td>3</td></tr></table></main>
    <footer>FOOTER JUNK</footer><script>var secret=1</script></body></html>"""
    ex = extract(html, "http://x.com/")
    for junk in ("NAVLINK", "ACCEPT COOKIES", "BUY NOW", "FOOTER JUNK", "secret"):
        assert junk not in ex.text
    assert "# Pricing" in ex.text and "- Basic $5" in ex.text and "Plan | Seats" in ex.text and "Basic | 3" in ex.text
    assert ex.title == "T" and ex.description == "D" and ex.lang == "en"
    assert "http://x.com/x" in ex.links                          # nav links still feed discovery


def test_spa_shell_detected_and_challenge_flagged():
    shell = '<html><head><title>x</title></head><body><div id="root"></div><script type="module" src="/a.js"></script></body></html>'
    assert extract(shell, "http://x.com/").spa_shell
    assert not extract("<html><body><main><h1>Hi</h1><p>" + "text " * 50 + "</p></main></body></html>", "http://x.com/").spa_shell
    assert extract('<div class="g-recaptcha"></div>', "http://x.com/").challenge


# ------------------------------------------------------------------ crawl behaviour (mini site)
def test_mini_site_behaviours(mini_site, tenant_name):
    rep = run(mini_site, tenant_name, use_browser=False, retries=2, max_depth=2)
    ok, byurl = urls(rep, "ok"), {p["url"].replace(mini_site, ""): p for p in rep["pages"]}
    # retries: /flaky returned 503 twice then 200
    assert byurl["/flaky"]["success"] and byurl["/flaky"]["status"] == 200
    # redirects: final url recorded
    assert byurl["/old"]["final_url"].endswith("/new") or "/new" in byurl
    # robots disallow honoured and never requested
    assert any(s["reason"] == "robots_disallowed" and "/secret/x" in s["url"] for s in rep["skipped"])
    # external domain + non-page files skipped
    reasons = {s["reason"] for s in rep["skipped"]}
    assert {"external_domain", "non_page_extension"} <= reasons
    # tracking-param variants collapse to ONE canonical url
    assert sum(1 for u in rep["pages"] if u["url"].split("?")[0].endswith("/canon")) == 1
    # duplicate content on different URLs detected (one of /a,/b is a duplicate of the other)
    dups = rep["duplicate_pages"]
    assert len(dups) == 1 and {dups[0]["url"].replace(mini_site, ""), dups[0]["duplicate_of"].replace(mini_site, "")} == {"/a", "/b"}
    # 404 -> failed and reported, crawl continues
    assert any(f["url"].endswith("/missing") and "404" in f["error"] for f in rep["failed_pages"])
    # depth limit: deep3 is at depth 4 from home (home->old->new? ...) must not be crawled with max_depth=2
    assert not any(p["url"].endswith("/deep3") for p in rep["pages"])
    # pagination: rel=next page is followed (?page=3) even though only linked via <link rel=next>
    assert any("page=3" in p["url"] for p in rep["pages"])
    # robots.txt crawl-delay is applied
    assert rep["crawl_delay_used"] >= 0.3


def test_max_depth_and_max_pages_limits(mini_site, tenant_name):
    rep = run(mini_site, tenant_name, use_browser=False, max_depth=6)
    assert any(p["url"].endswith("/deep3") for p in rep["pages"])         # reached through nested internal links
    rep2 = asyncio.run(Crawler(mini_site, tenant_name, CrawlConfig(delay=0, max_pages=3, use_browser=False)).run())
    assert rep2["total_crawled_attempts"] == 3
    assert any(s["reason"] == "max_pages_reached" for s in rep2["skipped"])


def test_crawl_delay_actually_spaces_requests(mini_site, tenant_name):
    t = time.time()
    asyncio.run(Crawler(mini_site, tenant_name, CrawlConfig(delay=0, max_pages=6, concurrency=4, use_browser=False)).run())
    assert time.time() - t >= 5 * 0.3 * 0.9          # 6 fetches spaced by robots Crawl-delay 0.3s even with 4 workers


def test_original_content_is_saved(mini_site, tenant_name):
    run(mini_site, tenant_name, use_browser=False, max_depth=1)
    pages = list((settings.tenant_dir(tenant_name) / "raw" / "pages").glob("*.json"))
    assert pages
    d = json.loads(pages[0].read_text())
    assert d["text"] and d["url"].startswith(mini_site) and d["crawl"]["crawled_at"]
    assert (settings.tenant_dir(tenant_name) / "raw" / "crawl_report.json").exists()


# ------------------------------------------------------------------ real sites (acceptance criteria)
def test_html_site_sitemap_gaps_robots_and_dedupe(sites, tenant_name):
    rep = run(sites["html"], tenant_name, use_browser=False)
    ok = urls(rep, "ok") | urls(rep, "insufficient_content")
    # present in sitemap
    assert "products/panel-x400.html" in ok
    # ABSENT from sitemap.xml but reachable by internal links, incl. nested + paginated + footer/nav
    for hidden in ("hidden-offer.html", "about/team.html", "blog/post-1.html", "blog/post-2.html"):
        assert hidden in ok, hidden
        assert sites["html"] + "/" + hidden in rep["found_only_via_links"]
    assert "blog/page/2" in ok            # paginated listing: crawled (thin page, so flagged insufficient but still stored)
    assert any(f["url"].endswith("blog/page/2") for f in rep["insufficient_content_pages"])
    assert not any("private" in u for u in ok)                              # robots Disallow honoured
    assert rep["crawl_delay_used"] >= 0.2                                   # robots Crawl-delay honoured
    assert rep["dynamically_rendered_pages"] == 0                           # static pages must not need the browser
    assert sum(1 for p in rep["pages"] if p["url"].rstrip("/") == sites["html"]) == 1   # ?utm / index.html variants collapsed


def test_php_site(sites, tenant_name):
    rep = run(sites["php"], tenant_name, use_browser=False)
    ok = urls(rep, "ok")
    assert {"?page=services", "?page=team", "?page=contact", "?page=whitening"} <= ok       # query-routed pages, nested link only
    assert not any("utm_source" in u for u in ok)                                         # tracking param stripped
    text = " ".join(json.loads(f.read_text())["text"] for f in (settings.tenant_dir(tenant_name) / "raw/pages").glob("*.json"))
    for needle in ("$350", "Dr. Amelia Park", "Closed Sunday and Monday", "lightens teeth up to 8 shades"):
        assert needle in text, needle


@pytest.mark.parametrize("site,must_have,needles", [
    ("react", {"services", "services/catering", "services/custom-cakes/gallery", "contact"}, ["$12 per guest", "207-555-0143", "lemon-blueberry"]),
    ("vue", {"pricing", "pricing/faq", "docs/getting-started/deploy"}, ["$24 per user", "quill publish", "14-day free trial"]),
])
def test_client_side_rendered_spas_without_sitemap(sites, tenant_name, site, must_have, needles):
    rep = run(sites[site], tenant_name)
    assert rep["found_in_sitemap"] == 0                                    # no sitemap exists: discovery is by links only
    ok = urls(rep, "ok")
    assert must_have <= ok, must_have - ok
    assert rep["dynamically_rendered_pages"] == rep["successful_pages"] >= len(must_have)   # every page needed JS rendering
    text = " ".join(json.loads(f.read_text())["text"] for f in (settings.tenant_dir(tenant_name) / "raw/pages").glob("*.json"))
    for n in needles:
        assert n in text, n
    # HTTP-only crawl of the same SPA must visibly fail: proves the browser level is what extracts the content
    bare = run(sites[site], tenant_name + "-b", use_browser=False)
    assert bare["successful_pages"] == 0
    from tests.conftest import purge_tenant
    purge_tenant(tenant_name + "-b")


def test_react_button_only_route_found_by_interaction(sites, tenant_name):
    """/services/custom-cakes/gallery is reachable ONLY via a <button onClick=navigate()>, never an <a href>."""
    assert any(p["url"].endswith("custom-cakes/gallery") and p["success"] for p in run(sites["react"], tenant_name)["pages"])
    off = run(sites["react"], tenant_name, interact=False)
    assert not any(p["url"].endswith("custom-cakes/gallery") for p in off["pages"])


def test_nextjs_ssr_served_over_http_and_validated(sites, tenant_name):
    rep = run(sites["next"], tenant_name)
    ok = urls(rep, "ok")
    assert {"services", "about", "contact", "menu/camp-kitchen"} <= ok         # dynamic route [slug] reached via link
    assert rep["static_or_server_rendered_pages"] == rep["successful_pages"]  # SSR: browser validated, HTTP content already complete
    text = " ".join(json.loads(f.read_text())["text"] for f in (settings.tenant_dir(tenant_name) / "raw/pages").glob("*.json"))
    assert "$1,450 per person" in text and "peach cobbler" in text and "Wilderness First Responder" in text
