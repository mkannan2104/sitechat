# chatbot-ai backend — local multi-tenant RAG chatbot engine

> Part of the monorepo: see `../README.md` for the UI + one-command start. This file documents the backend/CLI/API.

Crawl a customer's website → structure it with a local LLM → index it in Qdrant → answer questions **only** from that
customer's knowledge. Runs entirely on an Apple-Silicon Mac (MLX GPU). No cloud AI APIs, no Ollama, no UI — CLI + HTTP API.

```
                    ┌──────────────────────────── chatbot-ai ────────────────────────────┐
 website ──► crawler (HTTP → Playwright) ──► processing (LLM JSON) ──► chunk+embed (BGE) ──► Qdrant
                                                                                              │ tenant_id + chatbot_id filter
 NestJS / curl ──► FastAPI ──► RAG engine ──► retrieve ─► confidence gate ─► grounded prompt ──┘
                                   │
                                   └──► OpenAI-compatible endpoint  ──►  local MLX server  (today)
                                                                     └►  vLLM / any /v1 server (cloud, later)
```

The RAG/app layers never import MLX. They only speak the OpenAI chat-completions protocol to `CHATBOT_AI_LLM_BASE_URL`.

## Quick start

```bash
cd backend
source .venv/bin/activate            # puts `chatbot-ai` on PATH (Python 3.12 venv)
chatbot-ai setup                     # idempotent: checks system, starts Qdrant (Docker), downloads models, creates .env
chatbot-ai server start              # Qdrant + MLX inference (:8081) + API (:8000), all in the background
chatbot-ai crawl https://example.com --tenant company-a
chatbot-ai process --tenant company-a
chatbot-ai index   --tenant company-a
chatbot-ai chatbot create --tenant company-a --company "Example Inc" --industry saas
chatbot-ai chatbot test   --tenant company-a            # interactive; add -q "question" for a single shot
chatbot-ai server stop [--with-qdrant]
```

## CLI

| command | what it does |
|---|---|
| `setup` | verify machine/deps, install Playwright Chromium if missing, start Qdrant, create `.env` (never overwrites), download models |
| `models download [--role llm\|embedding\|reranker]` / `list` / `status` | model files on disk; what is loaded + RAM |
| `crawl URL --tenant T [--max-pages --max-depth --concurrency --delay --no-browser --force-browser --subdomains]` | crawl + report (see below) |
| `process --tenant T` | per-page LLM summary / category / facts / products / Q&A; original text kept |
| `index --tenant T [--chatbot C]` | chunk → embed → Qdrant (replaces that chatbot's vectors only) |
| `chatbot create/list/test` | per-tenant chatbot config; terminal chat using the same engine as the API |
| `server start/stop`, `status`, `health` | process management; `health` exits 1 if anything is down |
| `benchmark [--tenant T]` | measures speed/latency/memory on this machine (writes `data/benchmarks/`) |
| `apikey create NAME --tenant T [--tenant T2]` / `list` | tenant-scoped API keys (hash stored, shown once) |

## Crawler

Hybrid: **HTTP + BeautifulSoup first**; a page is re-rendered in **headless Chromium (Playwright)** only when it looks like
an un-hydrated JS shell (empty `#root/#app/app-root` + scripts) or is thin and script-driven. The browser result replaces the
HTTP result only if it actually adds content or links ("Level 3 validation"), so SSR sites (Next.js) stay on the cheap path.
Browser pass: waits for text to stabilise, scrolls (lazy load), clicks "load more" and up to 4 plain buttons, and records
`history.pushState` navigations → finds routes that only exist behind a button.

Discovery: robots.txt sitemaps + `/sitemap.xml` (+ index files, .gz) **and** recursive link discovery (nav, footer, rendered
links, `rel=next`, canonical). Sitemap is never required. Queue with max depth / max pages / concurrency / delay.
Respects robots.txt (Disallow + **fractional** Crawl-delay), never solves CAPTCHAs or logs in (challenge pages are reported as
`blocked`). URLs are normalised (tracking params, fragments, `index.html`, default ports) and duplicate content is detected
by canonical URL and content hash. Every page records: original/final URL, status, method (http|browser), title, text length,
internal links, depth, success, timestamp. `crawl_report.json` lists discovered/crawled/dynamic/static/failed/duplicate/
skipped-with-reasons/insufficient pages and which pages were found *only* through links.

Output: `data/tenants/<tenant>/raw/pages/<id>.json` (+ `.html.gz`), `crawl_report.json`, `crawl_pages.jsonl`.

## Answering rules (`chatbot_ai/rag`)

1. Retrieve (multi-clause questions are searched clause-by-clause and merged) with a hard `tenant_id`+`chatbot_id` filter.
2. Cosine pre-filter (`min_score`, default 0.45) — cheap, **never rejects legitimate questions** but is *not* a reliable junk
   detector (measured: on-topic best-scores 0.49–0.86, off-topic up to 0.56).
3. Grounded prompt: only numbered SOURCES; the model must answer `NO_ANSWER` if they don't contain the answer. `NO_ANSWER`
   anywhere in the output → the configured fallback message. This LLM check is what rejects unsupported questions.
4. Conversation history is context for resolving "it/that", labelled as non-authoritative; prompt-injection and "other
   customer" requests get the fallback. Sources returned are the pages the model cited.
5. `knowledge_only=false` lets the bot answer general questions but forbids company claims without sources.

Industries: healthcare, ecommerce, education, manufacturing, real_estate, finance, saas, general (preset guardrails each).
Per-chatbot: company name, industry, personality, language, custom instructions, welcome/fallback message, max response
tokens, knowledge-only mode, optional confidence override.

## HTTP API (`http://127.0.0.1:8000`, OpenAPI at `/docs`)

Auth: `Authorization: Bearer <key>` or `X-API-Key`. Admin keys = `CHATBOT_AI_API_KEYS`; tenant keys = `chatbot-ai apikey create`.
Tenant keys get **403** on any other tenant (chat, stream, jobs, crawl, chatbots, OpenAI endpoint).

| method & path | purpose |
|---|---|
| `GET /health` | public; `{status, llm_endpoint, qdrant}` (503 if degraded) |
| `GET /models`, `GET /v1/models` | LLM endpoint + local model files |
| `GET /status` | requests, cache stats, RAM, vector count |
| `POST /crawl` `{tenant_id,url,max_pages,max_depth,concurrency,delay,use_browser}` → 202 `{job_id}` | background crawl |
| `GET /crawl/status/{job_id}` (alias `/jobs/{id}`) | `queued/running/completed/failed`, progress, result |
| `POST /knowledge/process` `{tenant_id}` · `POST /knowledge/index` `{tenant_id,chatbot_id}` → 202 | background jobs |
| `GET /chatbots?tenant_id=` · `POST /chatbots[?overwrite=true]` | chatbot configs |
| `POST /chat` `{tenant_id,chatbot_id,message,history[]}` | `{answer,sources[],grounded,fallback,confidence,cached,reason,timings_ms}` |
| `POST /bot/{tenant_id}[/{chatbot_id}]` `{message,history[]}` | short per-chatbot URL (what the UI hands out): `{answer,sources,grounded,fallback}` |
| `POST /sites` `{url,max_pages?}` → 202 · `GET /sites/{id}` · `GET /sites/{id}/events` (SSE) | one-click URL → chatbot build (admin key). Events carry `{status, stages[5], result}`; `result` = endpoint, scoped key, JS script |
| `POST /chat/stream` (same body) | SSE: `{"type":"token","text"}`… optional `{"type":"replace","text"}` (late refusal: **replace what you showed**), `{"type":"done",…full result}`, then `data: [DONE]` |
| `POST /v1/chat/completions` | OpenAI-shaped; `model` = `"<tenant_id>/<chatbot_id>"`; `stream` supported; extra fields `sources`, `grounded` |

NestJS (any HTTP client works):

```ts
const { data } = await this.http.axiosRef.post('http://127.0.0.1:8000/chat',
  { tenant_id: 'company-a', message, history }, { headers: { Authorization: `Bearer ${key}` } });
// or the OpenAI SDK: new OpenAI({ baseURL: 'http://127.0.0.1:8000/v1', apiKey: key }) with model 'company-a/default'
```

## Moving to a cloud GPU

Run vLLM (or any OpenAI-compatible server) and set `CHATBOT_AI_LLM_BASE_URL`, `CHATBOT_AI_LLM_API_KEY`,
`CHATBOT_AI_LLM_MODEL_NAME`; point `CHATBOT_AI_QDRANT_URL` at a hosted Qdrant. Tenant knowledge (`data/tenants`) and chatbot
configs are plain JSON + vectors, independent of the runtime. Verified: the identical RAG code works against stock
`mlx_lm.server` (a second, independent implementation of the protocol). **vLLM itself was not tested here.**
Re-embedding is only needed if you change the embedding model.

## Tests

`pytest tests` — needs the servers/Docker/Chromium/models (it starts what is missing). Uses real everything: a hostile
in-process mini-site, five framework sites in `testsites/` (static HTML, PHP via Docker, React+Vite SPA, Vue+Vite SPA,
Next.js SSR; started by `scripts/testsites.sh`), the real LLM, embeddings and Qdrant. Test tenants are `pytest-*` and are
deleted afterwards. See `logs/final_test_run.log` for the last run.

## Layout

```
chatbot_ai/{cli,models,inference,crawler,processing,embedding,vectorstore,rag,chatbots,jobs,api}  config.py logging_setup.py benchmark.py
tests/  testsites/  scripts/  data/{models,qdrant,tenants,jobs,benchmarks}  logs/  run/
```
