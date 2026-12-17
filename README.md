# SiteChat

**Turn any website into an AI chatbot, entirely on your own machine.**

Sign up and enter a website URL. A background worker crawls the site, learns it with a local LLM and builds a chatbot.
You can then put the chatbot on any website with one line of code. Everything runs locally on Apple Silicon (MLX for the
LLM, Qdrant for vectors). No cloud AI APIs are used.

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=next.js)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-vector%20DB-DC244C)
![MLX](https://img.shields.io/badge/MLX-Apple%20Silicon-000000?logo=apple)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## Features

- **Website → chatbot in one step**: the crawler handles static HTML, SPAs (React, Vue) and SSR sites (Next.js, PHP), using Playwright when a page needs JavaScript.
- **Grounded answers**: RAG over each site's own content, with source links and a confidence gate to reduce hallucinations.
- **One-line embed**: a dependency-free Shadow DOM widget with streaming answers that works on any site.
- **Multi-tenant platform**: accounts, OTP email verification, per-chatbot allowed domains, rate limiting.
- **Scheduled re-crawls**: incremental, run in the background worker, independent of any user session.
- **Analytics and conversions**: conversations, conversion tracking (`window.SiteChat.track("signup")`), dashboards.
- **Private by design**: local LLM, local embeddings and local vector store. The LLM endpoint is OpenAI-compatible, so you can switch to vLLM later.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, SWR, Recharts |
| Widget | TypeScript, Shadow DOM, bundled with esbuild (no runtime dependencies) |
| Backend API | Python, FastAPI, SQLAlchemy 2, Alembic, Typer CLI |
| AI | MLX-LM (local LLM), sentence-transformers (BGE embeddings + reranker), Qdrant |
| Crawling | httpx, BeautifulSoup, lxml, Playwright |
| Data | SQLite (default) or PostgreSQL |
| Dev services | Docker (Qdrant, Mailpit) |

## Project structure

```
.
├── frontend/                 Next.js app: marketing site + SEO, auth, dashboard, embeddable widget
│   ├── src/app/(marketing)   public pages (/, features, how-it-works, pricing, docs, contact, legal) + sitemap/robots/OG
│   ├── src/app/(auth)        login, register, verify-email (OTP), forgot/reset password
│   ├── src/app/app           dashboard, chatbots, conversations, analytics, account
│   ├── src/app/api           BFF proxy (httpOnly session cookie → Bearer token), public widget proxy (SSE)
│   └── widget/src            widget.js source → public/widget.js (built by esbuild)
├── backend/                  Python engine + platform API  (details: backend/README.md)
│   ├── chatbot_ai/           crawler, processing, embedding, vectorstore, rag, api, cli, platform
│   ├── tests/                pytest suites (hermetic + integration)
│   ├── testsites/            local HTML / React / Vue / Next.js / PHP sites used by crawler tests
│   └── scripts/              helper scripts
├── start.sh                  starts everything with one command
└── stop.sh                   stops everything
```

## Getting started

### Prerequisites

- macOS on Apple Silicon (for the local MLX LLM)
- Python 3.11+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20+
- Docker (for Qdrant and Mailpit)

### Installation

```bash
git clone <your-repo-url> sitechat && cd sitechat

# backend
cd backend
uv venv --python 3.12 .venv
uv pip install -e ".[dev]"
.venv/bin/chatbot-ai setup        # checks the system, starts Qdrant, downloads models, creates .env

# frontend
cd ../frontend
npm ci
cp .env.example .env.local        # then set PROXY_SECRET to match CHATBOT_AI_PROXY_SECRET in backend/.env
```

### Run

```bash
./start.sh     # Qdrant + Mailpit (Docker), LLM, API, worker, Next.js (builds on first run) → http://127.0.0.1:3000
./stop.sh      # add --with-qdrant to stop the Qdrant container too
```

| Service | URL |
|---|---|
| Web app | http://127.0.0.1:3000 |
| API docs (Swagger) | http://127.0.0.1:8000/docs |
| Local email inbox (Mailpit) | http://127.0.0.1:8025 |

### Configuration

Emails (OTP codes, "chatbot ready", and so on) go to **Mailpit** until you configure real SMTP in `backend/.env`
(`CHATBOT_AI_SMTP_*`, see [`backend/.env.example`](backend/.env.example)). Before deploying, set `CHATBOT_AI_APP_URL`
(backend) and `NEXT_PUBLIC_SITE_URL` (`frontend/.env.local`) to your public domain. `CHATBOT_AI_PROXY_SECRET` and
`PROXY_SECRET` must match.

### Embedding the widget

```html
<script src="https://YOUR_APP/widget.js" data-chatbot-id="cb_…" async></script>
```

## How it works

- **Creating a chatbot** queues a crawl execution in the database and returns immediately. The **worker** process
  (`python -m chatbot_ai.platform.worker`, started by `chatbot-ai server start`) runs the 9 stages:
  URL Validated, Crawling Started, Pages Discovered, Content Extracted, Content Indexed, Chatbot Generated,
  API Endpoint Created, Widget Script Generated, Completed.
  - Progress lives in the database, so it survives closing the browser, logging out and restarting the worker
    (interrupted runs are re-queued).
- **Scheduled crawls:** hourly, 6h, 12h, daily, weekly or a custom cron. They run in the worker, independent of any user session.
  - Re-crawls are incremental: new and changed pages are re-processed and re-embedded.
  - Pages that return 404/410 are deleted from the index. Pages that are only temporarily unreachable are removed after 3 failures.
  - A truncated crawl never deletes pages.
- **Widget:** `<script src="https://APP/widget.js" data-chatbot-id="cb_…" async></script>`.
  - Shadow DOM, streaming answers, sources, per-tab transcript and the visitor id are restored after reloads.
  - Honours each chatbot's allowed domains, and is rate-limited.
- **Conversions:** a conversation is converted when its visitor later triggers a rule within 7 days:
  - a page visit (URL contains …)
  - a custom event (`window.SiteChat.track("signup")`)
  - a source-link click

  Conversion rate = converted conversations ÷ conversations. Dashboard test chats are excluded from analytics.

## Database

The platform database is SQLite (`backend/data/platform.db`, WAL mode) by default, or PostgreSQL when
`CHATBOT_AI_DATABASE_URL=postgresql+psycopg://user:password@server/dbname` is set (install the driver with
`uv pip install "psycopg[binary]"`). The schema is owned by **Alembic migrations** in
`backend/chatbot_ai/platform/migrations/versions/`; tables are never created ad hoc.

- `./start.sh` (or `chatbot-ai server start`) applies pending migrations before the API and worker start. On SQLite an
  online backup is written to `data/backups/` first (last 10 kept), and the whole upgrade runs in one transaction: if any
  step fails, nothing is changed.
- Databases created before migrations existed are recognised and adopted with their data.
- The API and worker also check the schema at start. Simultaneous starts are serialised with a lock (a file lock on
  SQLite, an advisory lock on PostgreSQL). Set `CHATBOT_AI_DB_AUTO_MIGRATE=false` to make processes refuse to start on an
  old schema instead of migrating.
- The database enforces integrity itself: named foreign keys with `ON DELETE CASCADE`, unique constraints, and CHECK
  constraints on every status/enum column and on counters and ranges. Indexes match the real queries.
- Hot paths are concurrency-safe: the rate limiter, OTP attempt counting, conversation counters, the crawl queue claim
  and email retries are all atomic SQL updates.
- The worker prunes expired rate-limit windows, codes and sessions every hour.

| Command (`backend/.venv/bin/chatbot-ai db ...`) | What it does |
|---|---|
| `current` | Shows the database, its revision and the latest revision |
| `upgrade [REV]` | Applies migrations (backup first on SQLite) |
| `downgrade REV --yes` | Reverts to REV (`-1`, `base` or a revision id); backup first |
| `history` | Lists migrations; `*` marks the applied one |
| `check` | Exits with code 1 if the database is behind or the models differ from the migrated schema (use in CI) |
| `revision -m "add x"` | Developers: autogenerates a new migration from model changes. Review it before committing |
| `backup` | Online SQLite backup to `data/backups/` |
| `stamp REV` | Marks a hand-checked database as being at REV without running anything |

To change the schema, edit `platform/models.py`, run `chatbot-ai db revision -m "..."`, review the generated file, run
`chatbot-ai db upgrade`, then run `chatbot-ai db check`.

## Emails

All emails are built from one set of shared parts in `backend/chatbot_ai/platform/email_templates.py`: header, greeting, content blocks, button, security notice and footer (support contact, website, Privacy/Terms, email settings, unsubscribe, copyright). Each email has an HTML version that works in Gmail, Outlook and phone mail apps, plus a plain-text version. Times are shown in each person's own time zone.

| Group | Emails |
|---|---|
| Account | email confirmation code, sign-in code (on every sign-in), password reset code, welcome, password changed, account deleted |
| Chatbots | created, still setting up / setting up again, ready, setup didn't finish (with what to do next) |
| Updates | update finished / didn't finish (what ran, period covered, status, results, next update); daily or weekly summary at 08:00 local time |

Sign-in codes, password and account emails are always sent. Everything else follows each person's email settings, and has a one-click unsubscribe link (also offered through the `List-Unsubscribe` header). Each email is sent at most once, failed sends are retried automatically, and the delivery history is shown under Notifications in the app.

```bash
chatbot-ai email status                 # settings in use, connection check, recent failures
chatbot-ai email preview --tz Asia/Kolkata   # render every email to data/email-previews/ (nothing is sent)
chatbot-ai email test --to you@example.com   # one real test email (--all: a sample of every email)
chatbot-ai email log                    # delivery history
```

## Security

- Passwords use scrypt. Sessions are opaque tokens: sha256-hashed in the database, held in an httpOnly SameSite=Lax
  cookie, never readable by JavaScript.
- OTPs expire after 10 minutes, allow 5 attempts and have a 60 s resend cooldown. Login, OTP, reset, contact and widget
  endpoints are DB-backed rate-limited.
- Forgot-password does not reveal whether an account exists. A password reset revokes all sessions.
- Every chatbot endpoint is owner-scoped (other users get 404). Each chatbot's vectors are isolated by tenant.
- The crawler fetches any URL, including private addresses (the local tests need this). Block private ranges before a
  public multi-user deployment.

## Tests

Backend tests are run with `cd backend && .venv/bin/python -m pytest tests`:
- `test_platform.py` is hermetic (a fresh database built by the migrations, captured email, fake engine). It covers
  auth/OTP (including parallel guessing), isolation, lifecycle, schedules, the widget, conversions, analytics, and email
  de-duplication and retries.
- `test_migrations.py` covers:
  - a fresh install that matches the models exactly
  - downgrade and upgrade round trips
  - CHECK, foreign key and cascade enforcement
  - adoption of pre-migration databases with all data kept
  - complete rollback of a failing upgrade
  - concurrent starts
  - the atomic rate limiter
- Both run on SQLite, and also on PostgreSQL when `CHATBOT_AI_TEST_PG_URL` points to a server. For example:
  `docker run -d --rm -e POSTGRES_PASSWORD=pw -p 127.0.0.1:55432:5432 postgres:16-alpine`, then
  `CHATBOT_AI_TEST_PG_URL=postgresql+psycopg://postgres:pw@127.0.0.1:55432/postgres`.
- The other suites use the real LLM, Qdrant and Chromium.

The frontend has `npm run typecheck` and `npm run build`. The end-to-end flows were verified with Playwright in Chromium:
- register → OTP → dashboard
- background build while the browser is closed
- settings, schedule and manual crawl
- logout, reset password and expired session
- mobile layout
- the widget on static HTML, PHP, React, Vue and Next.js host sites

Angular and WordPress embeds are documented but were not tested locally.

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, and
[SECURITY.md](SECURITY.md) to report a vulnerability.

## License

Released under the [MIT License](LICENSE).
