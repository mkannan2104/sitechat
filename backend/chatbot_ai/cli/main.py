"""chatbot-ai command line interface."""
from __future__ import annotations
import asyncio, json, platform, re, secrets, shutil, sys
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse
import psutil, typer
from rich.console import Console
from rich.table import Table
from ..chatbots import config as cb
from ..chatbots.config import ChatbotConfig, Industry, PERSONALITIES
from ..config import ROOT, settings
from ..models import manager as models
from . import services as svc

app = typer.Typer(help="Local multi-tenant RAG chatbot engine (MLX + Qdrant).", no_args_is_help=True, add_completion=False)
models_app = typer.Typer(help="Download and inspect models.", no_args_is_help=True)
chatbot_app = typer.Typer(help="Create, list and test chatbots.", no_args_is_help=True)
server_app = typer.Typer(help="Start/stop the inference + API servers.", no_args_is_help=True)
apikey_app = typer.Typer(help="Manage tenant-scoped API keys.", no_args_is_help=True)
email_app = typer.Typer(help="Check and test outgoing email (SMTP).", no_args_is_help=True)
app.add_typer(email_app, name="email")
db_app = typer.Typer(help="Database migrations (Alembic) and backups.", no_args_is_help=True)
app.add_typer(db_app, name="db")
app.add_typer(models_app, name="models"); app.add_typer(chatbot_app, name="chatbot")
app.add_typer(server_app, name="server"); app.add_typer(apikey_app, name="apikey")
con = Console()


def fail(msg: str, code: int = 1):
    con.print(f"[red]error:[/red] {msg}"); raise typer.Exit(code)


def need_llm():
    if not svc.inference_ok():
        fail("LLM endpoint is not reachable. Run `chatbot-ai server start` first.")


def need_qdrant():
    if not svc.qdrant_ok():
        fail("Qdrant is not reachable. Run `chatbot-ai setup` or `chatbot-ai server start`.")


def slug_tenant(url: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (urlparse(url).hostname or "site").lower()).strip("-")[:48] or "site"


# ------------------------------------------------------------------ setup
@app.command()
def setup(skip_models: bool = typer.Option(False, help="Do not download models")):
    """Verify the machine, install missing pieces (never reinstalls what exists), start Qdrant, download models."""
    ok = True
    vm = psutil.virtual_memory()
    con.print(f"[bold]System[/bold]: {platform.platform()} · {platform.machine()} · Python {platform.python_version()} · RAM {vm.total/1e9:.0f} GB")
    if platform.machine() != "arm64":
        con.print("[yellow]warn[/yellow] not Apple Silicon: MLX will not work; point CHATBOT_AI_LLM_BASE_URL at another OpenAI-compatible server")
    if sys.version_info < (3, 11):
        fail("Python 3.11+ required")
    try:
        import mlx.core as mx
        con.print(f"[green]ok[/green] MLX {mx.__version__} device={mx.default_device()}")
    except Exception as e:
        con.print(f"[red]x[/red] MLX unavailable: {e}"); ok = False
    for mod in ("mlx_lm", "fastapi", "qdrant_client", "sentence_transformers", "playwright", "bs4"):
        try:
            __import__(mod); con.print(f"[green]ok[/green] {mod}")
        except ImportError:
            con.print(f"[red]x[/red] {mod} missing -> pip install -e ."); ok = False
    # Playwright browser binary
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            path = Path(p.chromium.executable_path)
        if path.exists():
            con.print("[green]ok[/green] Playwright Chromium present")
        else:
            con.print("installing Playwright Chromium (one-time download)...")
            import subprocess
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
    except Exception as e:
        con.print(f"[yellow]warn[/yellow] Playwright check failed: {e}")
    try:
        con.print(f"[green]ok[/green] Qdrant: {svc.start_qdrant()}")
    except Exception as e:
        con.print(f"[red]x[/red] Qdrant: {e}"); ok = False
    env = ROOT / ".env"
    if not env.exists():
        env.write_text(f"CHATBOT_AI_API_KEYS={secrets.token_urlsafe(24)}\n"); env.chmod(0o600)
        con.print(f"[green]ok[/green] generated an admin API key in {env}")
    else:
        con.print(f"[green]ok[/green] {env} exists (left untouched)")
    if not skip_models:
        models.download(progress=lambda s: con.print(s, markup=False))
    con.print("\n[bold green]setup complete[/bold green]" if ok else "\n[bold red]setup finished with problems[/bold red]")
    raise typer.Exit(0 if ok else 1)


# ------------------------------------------------------------------ models
@models_app.command("download")
def models_download(role: Optional[str] = typer.Option(None, help="llm | embedding | reranker (default: all)"),
                    skip_reranker: bool = typer.Option(False, help="skip the optional reranker")):
    """Download models into data/models (resumes / skips what is already there)."""
    if role and role not in models.registry():
        fail(f"unknown role {role!r}; choose from {list(models.registry())}")
    done = models.download(role, include_optional=not skip_reranker, progress=lambda s: con.print(s, markup=False))
    con.print(f"[green]done[/green] downloaded: {done or 'nothing new'}")


@models_app.command("list")
def models_list():
    t = Table("role", "repo", "runtime", "downloaded", "size MB", "required")
    for m in models.list_models():
        t.add_row(m["role"], m["repo"], m["runtime"], "[green]yes[/green]" if m["downloaded"] else "[red]no[/red]", str(m["size_mb"]), str(m["required"]))
    con.print(t)


@models_app.command("status")
def models_status():
    """What is loaded in memory right now."""
    import httpx
    ok = svc.inference_ok()
    con.print(f"LLM endpoint {settings.llm_base_url}: {'[green]up[/green]' if ok else '[red]down[/red]'}")
    if ok:
        try:
            h = httpx.get(svc.inference_health_url(), timeout=3).json()
            con.print(f"  model={h.get('model')} repo={h.get('repo')} requests_served={h.get('requests')}")
            if h.get("last_stats"):
                con.print(f"  last generation: {h['last_stats']}")
        except Exception:
            pass
    for name in ("inference", "api", "worker"):
        pid = svc.pid_of(name)
        if pid:
            con.print(f"  {name} pid {pid}: RSS {psutil.Process(pid).memory_info().rss/1e6:.0f} MB")
    con.print(f"System RAM: {psutil.virtual_memory().percent}% used, {psutil.virtual_memory().available/1e9:.1f} GB available")


# ------------------------------------------------------------------ crawl / process / index
@app.command()
def crawl(url: str, tenant: Optional[str] = typer.Option(None, help="tenant id (default: derived from the hostname)"),
          max_pages: int = settings.crawl_max_pages, max_depth: int = settings.crawl_max_depth,
          concurrency: int = settings.crawl_concurrency, delay: float = settings.crawl_delay,
          no_browser: bool = typer.Option(False, help="HTTP only (skip Playwright)"),
          force_browser: bool = typer.Option(False, help="render every page in the browser"),
          subdomains: bool = typer.Option(False, help="also crawl subdomains"),
          ignore_robots: bool = typer.Option(False, help="NOT recommended; only for sites you own")):
    """Crawl a website (sitemap + link discovery, HTTP then headless browser) and save raw page content."""
    from ..crawler.engine import CrawlConfig, Crawler
    from ..logging_setup import setup_logging
    setup_logging("cli")
    tenant = tenant or slug_tenant(url)
    cfg = CrawlConfig(max_pages=max_pages, max_depth=max_depth, concurrency=concurrency, delay=delay, use_browser=not no_browser,
                      force_browser=force_browser, allow_subdomains=subdomains, respect_robots=not ignore_robots)
    c = Crawler(url, tenant, cfg, on_progress=lambda p: con.print(f"  crawled {p['crawled']} ok={p['ok']} queued={p['queued']}", end="\r"))
    rep = asyncio.run(c.run())
    con.print(f"\n[bold]Crawl report[/bold] tenant={tenant} ({rep['seconds']}s)")
    for k in ("total_discovered_urls", "successful_pages", "dynamically_rendered_pages", "static_or_server_rendered_pages"):
        con.print(f"  {k}: {rep[k]}")
    con.print(f"  failed: {len(rep['failed_pages'])} · duplicates: {len(rep['duplicate_pages'])} · insufficient content: "
              f"{len(rep['insufficient_content_pages'])} · blocked: {len(rep['blocked_pages'])} · skipped: {rep['skipped_count']} {rep['skipped_reasons']}")
    con.print(f"  pages found ONLY via link discovery (not in sitemap): {len(rep['found_only_via_links'])}")
    con.print(f"  saved to {settings.tenant_dir(tenant)/'raw'} (crawl_report.json)")


@app.command()
def launch(url: str, tenant: Optional[str] = typer.Option(None, help="tenant id (default: from hostname)"),
           company: Optional[str] = typer.Option(None, help="company name (default: from the homepage title)"),
           industry: Industry = typer.Option(Industry.general), personality: str = "professional",
           max_pages: int = 50, max_depth: int = 3):
    """One command: start services -> crawl -> process -> index -> create chatbot -> print the chatbot URL."""
    import json as _json
    from ..api.auth import create_key
    from ..crawler.engine import CrawlConfig, Crawler
    from ..processing.processor import process_tenant
    from ..vectorstore.indexer import index_tenant
    tenant = tenant or slug_tenant(url)
    con.rule(f"[bold]Launching chatbot for {url}  (tenant: {tenant})")
    con.print("[bold]1/5[/bold] Starting services (Qdrant, LLM, API)...")
    for label, fn in (("qdrant", svc.start_qdrant), ("inference", svc.start_inference), ("api", svc.start_api)):
        try:
            con.print(f"   {label}: {fn()}")
        except Exception as e:
            fail(f"{label}: {e}")
    con.print("[bold]2/5[/bold] Crawling website...")
    c = Crawler(url, tenant, CrawlConfig(max_pages=max_pages, max_depth=max_depth),
                on_progress=lambda p: con.print(f"   discovered {p['discovered']} · crawled {p['crawled']} · ok {p['ok']} · queued {p['queued']}", end="\r"))
    rep = asyncio.run(c.run())
    con.print(f"\n   [green]{rep['successful_pages']} pages[/green] ({rep['dynamically_rendered_pages']} JS-rendered, "
              f"{rep['static_or_server_rendered_pages']} static) · failed {len(rep['failed_pages'])} · skipped {rep['skipped_count']}")
    if rep["successful_pages"] + len(rep["insufficient_content_pages"]) == 0:
        fail("no content could be extracted from this site (see crawl_report.json)")
    con.print("[bold]3/5[/bold] Summarising pages with the LLM...")
    st = asyncio.run(process_tenant(tenant, progress=lambda i, n, u: con.print(f"   [{i}/{n}] {u[:90]}", end="\r")))
    con.print(f"\n   done: {st}")
    con.print("[bold]4/5[/bold] Embedding and indexing...")
    con.print("   ", index_tenant(tenant, "default"))
    if not company:
        pages = [_json.loads(f.read_text()) for f in sorted((settings.tenant_dir(tenant) / "raw" / "pages").glob("*.json"))]
        home = min(pages, key=lambda d: d["crawl"]["depth"]) if pages else {}
        company = re.split(r"\s[–—|-]\s", home.get("title") or "")[0].strip() or tenant
    con.print(f"[bold]5/5[/bold] Creating chatbot for {company!r}...")
    cb.save(ChatbotConfig(tenant_id=tenant, company_name=company, industry=industry, personality=personality), overwrite=True)
    key = create_key(f"launch-{tenant}", [tenant])
    base = f"http://{settings.api_host}:{settings.api_port}"
    con.rule("[bold green]Chatbot ready")
    con.print(f"[bold]Chatbot URL (POST):[/bold] {base}/bot/{tenant}")
    con.print(f"[bold]Header:[/bold]  Authorization: Bearer {key}")
    con.print('[bold]Body (JSON):[/bold] {"message": "What services do you offer?"}')
    con.print("\n[dim]curl test:[/dim]")
    con.print(f"curl -s -X POST {base}/bot/{tenant} -H 'Authorization: Bearer {key}' -H 'Content-Type: application/json' "
              f"-d '{{\"message\":\"What do you do?\"}}'", markup=False, soft_wrap=True)
    con.print(f"\n[dim]Streaming: POST {base}/chat/stream · Docs: {base}/docs · Stop all: chatbot-ai server stop --with-qdrant[/dim]")


@app.command()
def process(tenant: str = typer.Option(..., help="tenant id")):
    """Summarise and structure every crawled page with the LLM (original text is kept)."""
    need_llm()
    from ..processing.processor import process_tenant
    st = asyncio.run(process_tenant(tenant, progress=lambda i, n, u: con.print(f"  [{i}/{n}] {u}")))
    con.print(f"[green]done[/green] {st}  -> {settings.tenant_dir(tenant)/'processed'}")


@app.command()
def index(tenant: str = typer.Option(...), chatbot: str = typer.Option("default", help="chatbot id to index for")):
    """Chunk, embed and store the tenant's knowledge in Qdrant (replaces that chatbot's previous vectors)."""
    need_qdrant()
    from ..vectorstore.indexer import index_tenant
    con.print(index_tenant(tenant, chatbot))


# ------------------------------------------------------------------ chatbots
@chatbot_app.command("create")
def chatbot_create(tenant: str = typer.Option(...), id: str = typer.Option("default", "--id"),
                   company: Optional[str] = typer.Option(None), industry: Optional[Industry] = typer.Option(None),
                   personality: str = typer.Option("professional", help=f"{', '.join(PERSONALITIES)} or free text"),
                   language: str = "English", instructions: str = typer.Option("", help="custom system instructions"),
                   welcome: Optional[str] = None, fallback: Optional[str] = None,
                   max_tokens: int = typer.Option(300, help="maximum response length in tokens"),
                   allow_general: bool = typer.Option(False, help="allow answers beyond company knowledge (default: knowledge-only)"),
                   force: bool = typer.Option(False, help="overwrite an existing chatbot")):
    company = company or typer.prompt("Company name")
    if industry is None:
        con.print("Industries: " + ", ".join(i.value for i in Industry))
        industry = Industry(typer.prompt("Industry", default="general"))
    kw = {k: v for k, v in dict(welcome_message=welcome, fallback_message=fallback).items() if v}
    try:
        cfg = ChatbotConfig(tenant_id=tenant, chatbot_id=id, company_name=company, industry=industry, personality=personality,
                            language=language, system_instructions=instructions, max_response_tokens=max_tokens,
                            knowledge_only=not allow_general, **kw)
        cb.save(cfg, overwrite=force)
    except FileExistsError as e:
        fail(str(e))
    except ValueError as e:
        fail(str(e))
    con.print(f"[green]created[/green] chatbot {tenant}/{id}")
    con.print(cfg.model_dump_json(indent=2))


@chatbot_app.command("list")
def chatbot_list(tenant: Optional[str] = None):
    t = Table("tenant", "chatbot", "company", "industry", "language", "knowledge-only", "max tokens")
    for c in cb.list_all(tenant):
        t.add_row(c.tenant_id, c.chatbot_id, c.company_name, c.industry.value, c.language, str(c.knowledge_only), str(c.max_response_tokens))
    con.print(t)


@chatbot_app.command("test")
def chatbot_test(tenant: str = typer.Option(...), chatbot: str = typer.Option("default"),
                 question: Optional[str] = typer.Option(None, "--question", "-q", help="ask once; omit for an interactive session"),
                 stream: bool = True, show_sources: bool = True):
    """Chat with a chatbot in the terminal (uses the same RAG engine as the API)."""
    need_llm(); need_qdrant()
    from ..rag.engine import RAGEngine
    try:
        cfg = cb.load(tenant, chatbot)
    except KeyError as e:
        fail(f"{e}. Create it with `chatbot-ai chatbot create --tenant {tenant}`")
    eng = RAGEngine()

    async def ask(q: str, hist: list[dict]) -> str:
        final = None; text = ""
        if stream:
            async for ev in eng.chat_stream(tenant, chatbot, q, hist):
                if ev["type"] == "token":
                    text += ev["text"]; con.print(ev["text"], end="", markup=False, highlight=False)
                elif ev["type"] == "replace":
                    con.print(ev["text"], end="", markup=False, highlight=False)
                elif ev["type"] == "done":
                    final = ev
            con.print()
        else:
            r = await eng.chat(tenant, chatbot, q, hist); final = r.dict(); con.print(r.answer, markup=False)
        if final is not None:
            meta = f"confidence={final['confidence']:.2f} reason={final['reason']} {final.get('timings_ms', {})}"
            con.print(f"[dim]{meta}[/dim]")
            if show_sources and final.get("sources"):
                con.print("[dim]sources: " + ", ".join(s["url"] for s in final["sources"]) + "[/dim]")
        return final["answer"] if final else text

    async def session():
        hist: list[dict] = []
        con.print(f"[bold]{cfg.company_name}[/bold]: {cfg.welcome_message}")
        if question:
            await ask(question, hist); return
        con.print("[dim](type 'exit' to quit)[/dim]")
        while True:
            try:
                q = typer.prompt("you")
            except (EOFError, typer.Abort):
                break
            if q.strip().lower() in ("exit", "quit"):
                break
            ans = await ask(q, hist)
            hist += [{"role": "user", "content": q}, {"role": "assistant", "content": ans}]
    asyncio.run(session())


# ------------------------------------------------------------------ servers / status
@server_app.command("start")
def server_start(no_api: bool = False):
    """Start Qdrant (docker), the MLX inference server and the API server in the background."""
    from ..config import placeholder_settings
    if bad := placeholder_settings():
        fail("backend/.env still contains example values copied from .env.example:\n  " + "\n  ".join(bad) +
             "\nFill in real values, or comment these lines out (#) to use the defaults "
             "(local SQLite database, local Mailpit inbox, http://127.0.0.1:3000).")
    from ..platform.email import is_local_catcher
    if not is_local_catcher() and (missing := [k for k, v in (("CHATBOT_AI_SMTP_USERNAME", settings.smtp_username),
                                                                ("CHATBOT_AI_SMTP_PASSWORD", settings.smtp_password)) if not v]):
        fail(f"backend/.env: email is set to {settings.smtp_host}:{settings.smtp_port} but {' and '.join(missing)} "
             f"{'are' if len(missing) > 1 else 'is'} empty. Fill {'them' if len(missing) > 1 else 'it'} in (Gmail: your address and a 16-character App Password), then start again.")
    from ..platform import schema
    try:                                   # migrate once, before API and worker start (they only verify)
        res = schema.upgrade()
        con.print(f"database: {'migrated ' + (res['from'] or 'empty') + ' -> ' if res['from'] != res['to'] else 'up to date at '}"
                  f"{res['to']}" + (f" (backup: {res['backup']})" if res["backup"] else ""))
    except Exception as e:
        fail(f"database migration failed, nothing was changed: {e}")
    for label, fn in (("qdrant", svc.start_qdrant), ("mailpit", svc.start_mailpit), ("inference", svc.start_inference),
                      ("api", None if no_api else svc.start_api), ("worker", None if no_api else svc.start_worker)):
        if fn is None:
            continue
        try:
            con.print(f"{label}: {fn()}")
        except Exception as e:
            fail(f"{label}: {e}")
    if not no_api:
        con.print(f"API: http://{settings.api_host}:{settings.api_port}  (docs: /docs)")
        from ..platform.email import is_local_catcher
        if is_local_catcher():
            con.print("[yellow]email: LOCAL TEST MODE - emails are caught by Mailpit (http://127.0.0.1:8025) and do NOT reach "
                      "real inboxes. For Gmail, fill in CHATBOT_AI_SMTP_USERNAME and CHATBOT_AI_SMTP_PASSWORD in backend/.env, then run: chatbot-ai email test --to you@example.com[/yellow]")
        else:
            con.print(f"email: delivering via {settings.smtp_host}:{settings.smtp_port} as {settings.smtp_from_email}")


@server_app.command("stop")
def server_stop(qdrant: bool = typer.Option(False, "--with-qdrant", help="also stop the Qdrant container")):
    con.print(f"worker: {svc.stop('worker')}")
    con.print(f"api: {svc.stop('api')}")
    con.print(f"inference: {svc.stop('inference')}")
    if qdrant:
        con.print(f"qdrant: {svc.stop_qdrant()}")


@app.command()
def status():
    """Services, models, tenants and resource usage."""
    t = Table("component", "state", "detail")
    t.add_row("inference (LLM)", "up" if svc.inference_ok() else "down", f"{settings.llm_base_url} pid={svc.pid_of('inference')}")
    t.add_row("API", "up" if svc.api_ok() else "down", f"http://{settings.api_host}:{settings.api_port} pid={svc.pid_of('api')}")
    t.add_row("Qdrant", "up" if svc.qdrant_ok() else "down", settings.qdrant_url)
    t.add_row("worker (crawls + scheduler)", "up" if svc.worker_ok() else "down", f"pid={svc.pid_of('worker')}")
    from ..platform import schema
    try:
        st = schema.status()
        t.add_row("database", "up to date" if st["up_to_date"] else "MIGRATION PENDING", f"{st['url']} rev={st['current']}")
    except Exception as e:
        t.add_row("database", "error", str(e)[:80])
    from ..platform.email import is_local_catcher
    t.add_row("email (SMTP)", "local test inbox" if is_local_catcher() else "real delivery",
              f"{settings.smtp_host}:{settings.smtp_port} from {settings.smtp_from_email}")
    con.print(t)
    vm = psutil.virtual_memory()
    con.print(f"RAM {vm.percent}% used ({vm.available/1e9:.1f} GB free) · disk data dir: {sum(f.stat().st_size for f in settings.data_dir.rglob('*') if f.is_file())/1e9:.2f} GB")
    root = settings.data_dir / "tenants"
    if root.exists():
        tt = Table("tenant", "crawled pages", "processed", "chatbots")
        for d in sorted(root.iterdir()):
            n = lambda p: len(list(p.glob("*.json"))) if p.exists() else 0
            tt.add_row(d.name, str(n(d / "raw" / "pages")), str(n(d / "processed")), ", ".join(p.stem for p in (d / "chatbots").glob("*.json")) if (d / "chatbots").exists() else "-")
        con.print(tt)


@app.command()
def health():
    """Check every dependency; exit code 1 if anything is unhealthy (usable in scripts / monitoring)."""
    from ..platform import schema
    try:
        db_ok = schema.status()["up_to_date"]
    except Exception:
        db_ok = False
    checks = {"database_schema": db_ok, "inference": svc.inference_ok(), "qdrant": svc.qdrant_ok(), "api": svc.api_ok(), "worker": svc.worker_ok(),
              "llm_model_files": models.is_downloaded(settings.llm_repo), "embedding_model_files": models.is_downloaded(settings.embed_repo)}
    for k, v in checks.items():
        con.print(f"{'[green]ok[/green]  ' if v else '[red]FAIL[/red]'} {k}")
    if not all(checks.values()):
        raise typer.Exit(1)


@app.command()
def benchmark(tenant: Optional[str] = typer.Option(None, help="include RAG end-to-end timings for this tenant"),
              chatbot: str = "default"):
    """Measure generation speed, embeddings, retrieval, RAG latency, concurrency and memory on THIS machine."""
    need_llm()
    if tenant:
        need_qdrant()
    from ..benchmark import run
    res = asyncio.run(run(tenant, chatbot))
    con.print_json(json.dumps(res))


@apikey_app.command("create")
def apikey_create(name: str, tenant: list[str] = typer.Option(..., "--tenant", help="tenant(s) this key may access (repeatable)")):
    from ..api.auth import create_key
    con.print(f"[bold]API key (shown once):[/bold] {create_key(name, tenant)}")


@apikey_app.command("list")
def apikey_list():
    from ..api.auth import list_keys
    for k in list_keys():
        con.print(k)


@email_app.command("status")
def email_status():
    """Show the SMTP settings in use, check the login, and list recent failed emails."""
    from sqlalchemy import select
    from ..platform.db import SessionLocal, init_db
    from ..platform.email import EmailConfigError, check_connection, is_local_catcher
    from ..platform.models import Notification
    mode = "[yellow]LOCAL TEST MODE (Mailpit) - nothing reaches real inboxes[/yellow]" if is_local_catcher() else "[green]real delivery[/green]"
    con.print(f"mode:     {mode}")
    con.print(f"server:   {settings.smtp_host}:{settings.smtp_port}  security={settings.smtp_security}  "
              f"user={settings.smtp_username or '(none)'}  password={'set' if settings.smtp_password else '(none)'}")
    con.print(f"from:     {settings.smtp_from_name} <{settings.smtp_from_email}>   reply-to: {settings.smtp_reply_to}   contact form -> {settings.contact_email}")
    con.print(f"links:    {settings.app_url}")
    ok = True
    try:
        con.print(f"[green]connection ok[/green]: {check_connection()}")
    except EmailConfigError as e:
        ok = False
        con.print(f"[red]connection FAILED[/red]: {e}")
    init_db()
    with SessionLocal() as db:
        rows = db.scalars(select(Notification).where(Notification.status == "failed").order_by(Notification.id.desc()).limit(10)).all()
        if rows:
            t = Table("when (UTC)", "kind", "to", "tries", "next retry", "error")
            for n in rows:
                t.add_row(f"{n.created_at:%Y-%m-%d %H:%M}", n.kind, n.to_email, str(n.attempts or 1),
                          f"{n.next_attempt_at:%H:%M}" if n.next_attempt_at else "-", (n.error or "")[:70])
            con.print("recent failed emails:"); con.print(t)
        else:
            con.print("no failed emails recorded")
    raise typer.Exit(0 if ok else 1)


@email_app.command("test")
def email_test(to: str = typer.Option(..., "--to", help="address to send the test email to"),
               all_templates: bool = typer.Option(False, "--all", help="send one sample of every email (marked as samples)")):
    """Send a real test email (or one sample of every email) through the configured SMTP server."""
    from ..platform.email import EmailConfigError, check_connection, is_local_catcher, send_raw
    from ..platform.email_templates import TEMPLATES, render, sample_contexts
    from ..platform.db import utcnow
    try:
        server = check_connection()
        con.print(f"connection ok: {server}")
        if all_templates:
            samples = sample_contexts()
            for kind in TEMPLATES:
                em = render(kind, samples[kind], name="Sample", unsubscribe_url=f"{settings.app_url}/unsubscribe?token=sample")
                send_raw(to, f"[Sample] {em.subject}", em.text, em.html)
                con.print(f"  sent sample: {kind}")
        else:
            em = render("test", {"when": utcnow(), "server": f"{settings.smtp_host}:{settings.smtp_port}"})
            send_raw(to, em.subject, em.text, em.html)
    except EmailConfigError as e:
        fail(str(e))
    except Exception as e:
        fail(f"the server accepted the login but refused the message: {type(e).__name__}: {e}")
    if is_local_catcher():
        con.print(f"[yellow]sent to the LOCAL Mailpit inbox only[/yellow] - open http://127.0.0.1:8025. "
                  "Configure real SMTP in backend/.env to reach real mailboxes.")
    else:
        con.print(f"[green]sent[/green] to {to} via {settings.smtp_host}. Check the inbox (and the spam folder the first time).")


@email_app.command("preview")
def email_preview(out: Path = typer.Option(None, "--out", help="folder for the previews (default: data/email-previews)"),
                  tz: str = typer.Option("UTC", "--tz", help="time zone for times shown in the previews")):
    """Render every email with sample values to HTML + plain text files (nothing is sent)."""
    from ..platform.email_templates import TEMPLATES, render, sample_contexts
    out = out or settings.data_dir / "email-previews"
    out.mkdir(parents=True, exist_ok=True)
    samples = sample_contexts()
    links = []
    for kind, t in TEMPLATES.items():
        em = render(kind, {**samples[kind], "tz": tz}, name="Alex Morgan",
                    unsubscribe_url=f"{settings.app_url}/unsubscribe?token=sample" if t.category else None)
        (out / f"{kind}.html").write_text(em.html)
        (out / f"{kind}.txt").write_text(f"Subject: {em.subject}\nPreview: {em.preheader}\n\n{em.text}")
        links.append(f'<li><a href="{kind}.html">{t.label}</a> - {em.subject} (<a href="{kind}.txt">text</a>)</li>')
        con.print(f"{kind:22} {em.subject}")
    (out / "index.html").write_text("<!doctype html><meta charset=utf-8><title>Email previews</title>"
                                    "<body style='font-family:system-ui;margin:32px'><h1 style='font-weight:600'>Email previews</h1>"
                                    f"<ul style='line-height:1.9'>{''.join(links)}</ul></body>")
    con.print(f"[green]wrote {len(TEMPLATES)} previews[/green] to {out}/index.html")


@email_app.command("log")
def email_log(limit: int = typer.Option(30, help="how many recent emails to show"),
              to: str = typer.Option("", help="only emails to this address")):
    """Delivery history: recent emails with their status, attempts and errors."""
    from sqlalchemy import select
    from ..platform.db import SessionLocal, init_db
    from ..platform.models import Notification
    init_db()
    with SessionLocal() as db:
        q = select(Notification).order_by(Notification.id.desc()).limit(limit)
        if to:
            q = q.where(Notification.to_email == to.strip().lower())
        t = Table("when (UTC)", "kind", "to", "status", "tries", "subject", "error")
        for n in db.scalars(q).all():
            st = "retrying" if n.status == "failed" and n.next_attempt_at else n.status
            colour = {"sent": "green", "failed": "red", "retrying": "yellow"}.get(st, "white")
            t.add_row(f"{n.created_at:%Y-%m-%d %H:%M}", n.kind, n.to_email, f"[{colour}]{st}[/{colour}]", str(n.attempts or 0),
                      n.subject[:48], (n.error or "")[:50])
        con.print(t)


@db_app.command("upgrade")
def db_upgrade(revision: str = typer.Argument("head", help="target revision (default: latest)"),
               no_backup: bool = typer.Option(False, help="skip the automatic SQLite backup")):
    """Apply pending migrations (SQLite: online backup first; the whole upgrade is one transaction)."""
    from ..platform import schema
    try:
        res = schema.upgrade(target=revision, backup=not no_backup)
    except Exception as e:
        fail(f"migration failed and was rolled back: {e}")
    if res["adopted"]:
        con.print(f"existing database adopted at {res['adopted']}")
    if res["from"] == res["to"]:
        con.print(f"already at {res['to']}")
    else:
        con.print(f"[green]migrated[/green] {res['from'] or 'empty'} -> {res['to']}" + (f"  backup: {res['backup']}" if res["backup"] else ""))


@db_app.command("downgrade")
def db_downgrade(revision: str = typer.Argument(..., help="target revision, e.g. 0002_notification_retry, -1 or base"),
                 yes: bool = typer.Option(False, "--yes", help="do not ask for confirmation")):
    """Revert migrations down to REVISION (a backup is taken first on SQLite). Can remove columns/tables and their data."""
    from ..platform import schema
    if not yes and not typer.confirm(f"Downgrade the database to {revision}? Data in removed columns/tables is lost"):
        raise typer.Exit(1)
    try:
        res = schema.downgrade(revision)
    except Exception as e:
        fail(f"downgrade failed and was rolled back: {e}")
    con.print(f"downgraded {res['from']} -> {res['to'] or 'empty'}" + (f"  backup: {res['backup']}" if res["backup"] else ""))


@db_app.command("current")
def db_current():
    """Show the database URL, its revision and the latest revision in the code."""
    from ..platform import schema
    st = schema.status()
    con.print(f"database: {st['url']}\ncurrent:  {st['current'] or '(empty)'}\nlatest:   {st['head']}\n"
              + ("[green]up to date[/green]" if st["up_to_date"] else "[yellow]migration pending - run: chatbot-ai db upgrade[/yellow]"))


@db_app.command("history")
def db_history():
    """List all migrations, oldest first."""
    from alembic.script import ScriptDirectory
    from ..platform import schema
    cur = schema.status()["current"]
    revs = list(ScriptDirectory.from_config(schema.alembic_config()).walk_revisions())[::-1]
    for r in revs:
        con.print(f"{'*' if r.revision == cur else ' '} {r.revision:32} {(r.doc or '').splitlines()[0]}")


@db_app.command("check")
def db_check():
    """Exit 1 if the database is not at the latest revision or the models differ from the migrated schema."""
    from ..platform import schema
    st = schema.status()
    problems = [] if st["up_to_date"] else [f"database at {st['current']}, code expects {st['head']}"]
    if st["up_to_date"]:
        problems += [f"model/migration drift: {d}" for d in schema.drift()]
    for p in problems:
        con.print(f"[red]FAIL[/red] {p}")
    if problems:
        raise typer.Exit(1)
    con.print(f"[green]ok[/green] schema at {st['head']} and identical to the models")


@db_app.command("stamp")
def db_stamp(revision: str):
    """Record REVISION as applied without running anything (only for adopting a database you have checked by hand)."""
    from ..platform import schema
    schema.stamp(revision)
    con.print(f"stamped {revision}")


@db_app.command("revision")
def db_revision(message: str = typer.Option(..., "-m", "--message"),
                autogenerate: bool = typer.Option(True, help="diff the models against the database")):
    """Create a new migration file (developers). Always review the generated file before committing it."""
    from alembic import command
    from ..platform import schema
    st = schema.status()
    if autogenerate and not st["up_to_date"]:
        fail("upgrade the database to the latest revision first, so the diff only contains your change")
    n = len(list((schema.MIGRATIONS_DIR / "versions").glob("[0-9][0-9][0-9][0-9]_*.py"))) + 1
    slug = re.sub(r"[^a-z0-9]+", "_", message.lower()).strip("_")[:40]
    script = command.revision(schema.alembic_config(), message=message, autogenerate=autogenerate, rev_id=f"{n:04d}_{slug}")
    con.print(f"created {script.path}  - review it, then run: chatbot-ai db upgrade")


@db_app.command("backup")
def db_backup():
    """Online backup of the SQLite database to data/backups (PostgreSQL: use pg_dump)."""
    from ..platform import schema
    from ..platform.db import engine, is_sqlite
    if not is_sqlite(engine):
        fail("PostgreSQL: use pg_dump for backups")
    con.print(f"backup written: {schema.backup_sqlite(engine, 'manual')}")


if __name__ == "__main__":
    app()
