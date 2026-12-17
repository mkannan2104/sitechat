"""Central configuration. Every value can be overridden via CHATBOT_AI_* env vars or .env."""
from __future__ import annotations
from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CHATBOT_AI_", env_file=str(ROOT / ".env"), extra="ignore")

    # paths
    data_dir: Path = ROOT / "data"
    log_dir: Path = ROOT / "logs"
    run_dir: Path = ROOT / "run"

    # models
    llm_repo: str = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
    embed_repo: str = "BAAI/bge-small-en-v1.5"
    rerank_repo: str = "BAAI/bge-reranker-base"
    embed_dim: int = 384

    # inference endpoint (OpenAI-compatible). Swap to vLLM by changing these two.
    llm_base_url: str = "http://127.0.0.1:8081/v1"
    llm_api_key: str = "local-inference-key"
    llm_model_name: str = "qwen3-4b-instruct-2507"
    inference_host: str = "127.0.0.1"
    inference_port: int = 8081
    inference_max_concurrency: int = 1       # MLX generation is serialized on one GPU
    inference_max_tokens_cap: int = 1024

    # API server
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_keys: str = "dev-api-key-change-me"   # comma separated
    require_auth: bool = True

    public_api_url: str = ""                   # base URL shown in generated endpoints/scripts (default http://api_host:api_port)
    cors_origins: str = "*"                    # comma separated; bearer-token API, no cookies, so "*" is safe for local use
    site_max_pages: int = 40                   # pages crawled by the one-click "create" flow
    site_max_depth: int = 3

    # ---- SaaS platform ----
    brand_name: str = "SiteChat"
    app_url: str = "http://127.0.0.1:3000"          # public URL of the Next.js app (links in emails, widget.js host)
    database_url: str = ""                         # default: sqlite:///<data_dir>/platform.db ; Postgres: postgresql+psycopg://...
    db_auto_migrate: bool = True                   # apply pending migrations at process start (else refuse to start until `chatbot-ai db upgrade`)
    db_pool_size: int = 5                          # PostgreSQL connection pool per process
    db_max_overflow: int = 10
    db_statement_timeout_ms: int = 30000           # PostgreSQL: abort runaway queries
    db_backup_keep: int = 10                       # SQLite: automatic pre-migration backups kept in data/backups
    session_days: int = 14
    otp_ttl_minutes: int = 10
    otp_resend_cooldown_s: int = 60
    otp_max_attempts: int = 5
    # Email. For Gmail / Google Workspace only SMTP_USERNAME (the address) and SMTP_PASSWORD (an App Password) are
    # needed; everything else below is filled in from them. With no username, emails go to the local Mailpit inbox.
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_host: str = ""                            # default: smtp.gmail.com when a username is set, else local Mailpit
    smtp_port: int = 0                             # default: 587 (Gmail) / 1025 (Mailpit)
    smtp_security: str = ""                        # none | starttls | ssl; default from the port
    smtp_from_email: str = ""                      # default: the username
    smtp_from_name: str = ""                       # default: brand_name
    smtp_reply_to: str = ""                        # Reply-To on every email; default: contact_email
    contact_email: str = ""                        # where the contact form goes; default: the sender address
    proxy_secret: str = ""                         # shared with the Next.js server; lets it pass the real client IP
    worker_poll_s: float = 2.0
    scheduler_tick_s: float = 20.0
    widget_rate_per_minute: int = 20
    min_custom_interval_minutes: int = 15

    # qdrant
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_path: str = ""                      # if set, use embedded local mode instead of a server
    qdrant_collection: str = "knowledge"
    qdrant_container: str = "chatbot-ai-qdrant"

    # RAG
    top_k: int = 6
    retrieve_k: int = 12
    use_reranker: bool = False
    min_score: float = 0.45                    # cosine floor on best chunk (BGE scores run lower than other models)
    context_score_delta: float = 0.15          # drop chunks scoring this far below the best hit (less distracting context)
    chunk_tokens: int = 220
    chunk_overlap: int = 40
    context_char_budget: int = 6000
    cache_size: int = 256

    # crawler defaults
    crawl_max_pages: int = 100
    crawl_max_depth: int = 4
    crawl_concurrency: int = 4
    crawl_delay: float = 0.5
    crawl_timeout: float = 20.0
    crawl_retries: int = 2
    crawl_user_agent: str = "ChatbotAI-Crawler/0.1 (+local)"
    min_text_chars: int = 200                  # below this the HTTP result is "insufficient" -> try browser

    @property
    def api_public_url(self) -> str:
        return (self.public_api_url or f"http://{self.api_host}:{self.api_port}").rstrip("/")

    def tenant_dir(self, tenant: str) -> Path:
        safe = "".join(c for c in tenant if c.isalnum() or c in "-_")
        if not safe or safe != tenant:
            raise ValueError(f"invalid tenant id: {tenant!r} (use letters, digits, - and _)")
        return self.data_dir / "tenants" / safe

    @model_validator(mode="after")
    def _email_defaults(self):
        """Fill unset SMTP values: Gmail when an address is given, otherwise the local Mailpit test inbox."""
        self.smtp_username = self.smtp_username.strip()
        self.smtp_password = self.smtp_password.replace(" ", "")      # Gmail shows App Passwords as "abcd efgh ijkl mnop"
        real = bool(self.smtp_username) or bool(self.smtp_host and self.smtp_host not in ("127.0.0.1", "localhost"))
        if not self.smtp_host:
            self.smtp_host = "smtp.gmail.com" if self.smtp_username else "127.0.0.1"
        if not self.smtp_port:
            self.smtp_port = 587 if real else 1025
        if not self.smtp_security:
            self.smtp_security = "ssl" if self.smtp_port == 465 else "starttls" if real else "none"
        if not self.smtp_from_email:
            self.smtp_from_email = self.smtp_username if "@" in self.smtp_username else "no-reply@sitechat.local"
        if not self.smtp_from_name:
            self.smtp_from_name = self.brand_name
        if not self.contact_email:
            self.contact_email = self.smtp_from_email if real else "support@sitechat.local"
        if not self.smtp_reply_to:
            self.smtp_reply_to = self.contact_email
        return self

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"


settings = Settings()
for _d in (settings.data_dir, settings.log_dir, settings.run_dir, settings.models_dir):
    _d.mkdir(parents=True, exist_ok=True)


_PLACEHOLDER_MARKERS = ("your-domain", "your-provider", "user:pass@host", "@host/", "<random hex>")


def placeholder_settings() -> list[str]:
    """Settings that still hold the example values from .env.example (copied but never filled in)."""
    checks = {"CHATBOT_AI_DATABASE_URL": settings.database_url, "CHATBOT_AI_APP_URL": settings.app_url,
              "CHATBOT_AI_SMTP_HOST": settings.smtp_host, "CHATBOT_AI_SMTP_USERNAME": settings.smtp_username,
              "CHATBOT_AI_SMTP_PASSWORD": settings.smtp_password, "CHATBOT_AI_SMTP_FROM_EMAIL": settings.smtp_from_email,
              "CHATBOT_AI_CONTACT_EMAIL": settings.contact_email, "CHATBOT_AI_PROXY_SECRET": settings.proxy_secret}
    return [f"{k}={v if 'PASSWORD' not in k else '...'}" for k, v in checks.items()
            if v and (v.strip() == "..." or any(m in v for m in _PLACEHOLDER_MARKERS))]
