# Security Policy

## Reporting a vulnerability

Please **do not** report security issues in public GitHub issues.

Use GitHub's [private vulnerability reporting](../../security/advisories/new) (the **Security** tab → **Report a vulnerability**) and include:

- a description of the issue and its impact
- steps to reproduce, or a proof of concept
- affected versions or commit

We aim to acknowledge reports within 3 business days and to share a fix timeline after triage.

## Supported versions

Only the latest version on the `main` branch receives security fixes.

## Deployment notes

- Set strong random values for `CHATBOT_AI_API_KEYS` and `CHATBOT_AI_PROXY_SECRET` / `PROXY_SECRET`. Never use the example values.
- The crawler can fetch private network addresses (the local tests need this). **Block private IP ranges before any public, multi-user deployment** to prevent SSRF.
- Restrict each chatbot's allowed domains so the widget cannot be embedded on other sites.
- Keep `.env` files, `backend/data/` (database, vectors, keys) and backups out of version control and off public storage.
