# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Demo test seed (`backend/scripts/seed_demo.py`) and screenshot capture (`backend/scripts/take_screenshots.py`) with fictional data.
- README screenshots, architecture diagram, step-by-step demo guide and SMTP setup guide.

## [0.1.0] - 2026-12-17

### Added
- Website crawler (HTTP + Playwright fallback) with sitemap discovery and incremental re-crawls.
- Local RAG engine: MLX LLM, BGE embeddings, reranker, per-tenant Qdrant collections and a confidence gate.
- FastAPI platform: accounts with OTP verification, sessions, chatbots, widget API, analytics and conversions.
- Background worker with a 9-stage build pipeline and scheduled crawls (hourly to weekly, or cron).
- Transactional email system with HTML and plain-text templates, retries and unsubscribe support.
- Alembic migrations for SQLite and PostgreSQL, with automatic backup before upgrade.
- Next.js 16 frontend: marketing site with SEO, auth flows, dashboard and analytics.
- Embeddable Shadow DOM widget with streaming answers and source links.
- `chatbot-ai` CLI and the one-command `start.sh` / `stop.sh` scripts.
