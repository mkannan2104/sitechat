# Contributing to SiteChat

Thanks for helping improve SiteChat! This guide covers the local setup, the checks to run and how to open a pull request.

## Development setup

Follow **Getting started** in the [README](README.md). In short:

```bash
cd backend && uv venv --python 3.12 .venv && uv pip install -e ".[dev]" && .venv/bin/chatbot-ai setup
cd ../frontend && npm ci && cp .env.example .env.local
cd .. && ./start.sh
```

For frontend work with hot reload, use `cd frontend && npm run dev` instead of the production server.

## Branches and commits

- Branch from `main`: `feature/<short-name>`, `fix/<short-name>` or `docs/<short-name>`.
- Keep commits focused. Use [Conventional Commits](https://www.conventionalcommits.org/) where you can:
  `feat: add weekly crawl schedule`, `fix(widget): restore transcript after reload`.
- Never commit secrets, `.env` files, databases, logs or downloaded models. `.gitignore` already excludes them.

## Checks before opening a PR

**Backend**

```bash
cd backend
.venv/bin/python -m pytest tests/test_platform.py tests/test_migrations.py   # hermetic, fast
.venv/bin/python -m pytest tests                                              # full suite (needs LLM, Qdrant, Chromium)
.venv/bin/chatbot-ai db check                                                 # models and migrations in sync
```

The crawler tests use the local sites in `backend/testsites/`. Install and build them once:

```bash
for d in react-spa vue-vite next-ssr; do (cd backend/testsites/$d && npm ci && npm run build); done
```

**Frontend**

```bash
cd frontend
npm run typecheck
npm run build
```

## Database changes

The schema is owned by Alembic. Edit `backend/chatbot_ai/platform/models.py`, then:

```bash
cd backend
.venv/bin/chatbot-ai db revision -m "describe the change"   # review the generated file
.venv/bin/chatbot-ai db upgrade
.venv/bin/chatbot-ai db check
```

Commit the migration file together with the model change.

## Pull requests

- Describe **what** changed and **why**. Link the issue if there is one.
- Add or update tests for behaviour changes.
- Update the README or `backend/README.md` when commands, settings or behaviour change.
- Include screenshots for UI changes.

## Reporting bugs and ideas

Use the issue templates on GitHub. For security problems, see [SECURITY.md](SECURITY.md) and do **not** open a public issue.
