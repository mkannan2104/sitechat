"""API keys. Admin keys (env CHATBOT_AI_API_KEYS) reach every tenant; keys created with
`chatbot-ai apikey create --tenant X` are bound to specific tenants and can never touch another."""
from __future__ import annotations
import hashlib, hmac, json, secrets
from dataclasses import dataclass
from fastapi import Header, HTTPException
from ..config import settings


@dataclass
class Principal:
    name: str
    tenants: list[str]           # ["*"] = admin

    def check_tenant(self, tenant_id: str) -> None:
        if "*" not in self.tenants and tenant_id not in self.tenants:
            raise HTTPException(403, f"this API key has no access to tenant {tenant_id!r}")

    @property
    def is_admin(self) -> bool:
        return "*" in self.tenants


def _file():
    return settings.data_dir / "api_keys.json"


def _h(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _load() -> dict:
    return json.loads(_file().read_text()) if _file().exists() else {}


def create_key(name: str, tenants: list[str]) -> str:
    key = "cai_" + secrets.token_urlsafe(32)
    data = _load()
    data[_h(key)] = {"name": name, "tenants": tenants}
    _file().write_text(json.dumps(data, indent=1))
    _file().chmod(0o600)
    return key                       # shown once; only the hash is stored


def list_keys() -> list[dict]:
    return [{"hash": h[:10], **v} for h, v in _load().items()]


def authenticate(authorization: str | None = Header(default=None), x_api_key: str | None = Header(default=None)) -> Principal:
    key = x_api_key or (authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None)
    if not settings.require_auth:
        return Principal("auth-disabled", ["*"])
    if not key:
        raise HTTPException(401, "missing API key (Authorization: Bearer <key> or X-API-Key)", headers={"WWW-Authenticate": "Bearer"})
    for admin in [k.strip() for k in settings.api_keys.split(",") if k.strip()]:
        if hmac.compare_digest(admin, key):
            return Principal("admin", ["*"])
    rec = _load().get(_h(key))
    if rec:
        return Principal(rec["name"], rec["tenants"])
    raise HTTPException(401, "invalid API key", headers={"WWW-Authenticate": "Bearer"})
