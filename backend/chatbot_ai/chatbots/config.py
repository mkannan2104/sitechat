"""Chatbot configuration + industry presets. Stored as JSON per tenant: independent of the inference runtime."""
from __future__ import annotations
import hashlib, json, re
from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field, field_validator
from ..config import settings


class Industry(str, Enum):
    healthcare = "healthcare"
    ecommerce = "ecommerce"
    education = "education"
    manufacturing = "manufacturing"
    real_estate = "real_estate"
    finance = "finance"
    saas = "saas"
    general = "general"


INDUSTRY_RULES: dict[Industry, str] = {
    Industry.healthcare: ("You represent a healthcare organisation. Never give a diagnosis, treatment advice or dosage guidance. "
                          "For medical questions beyond what the sources state, tell the user to consult a qualified clinician; "
                          "for emergencies tell them to contact local emergency services. Be calm, empathetic and precise about hours, services and insurance."),
    Industry.ecommerce: ("You represent an online/retail store. Focus on products, prices, availability, shipping, returns and order help. "
                         "Quote prices exactly as written in the sources and never promise discounts, stock or delivery dates that are not stated."),
    Industry.education: ("You represent an educational institution. Help with programmes, admissions, schedules, fees and policies. "
                         "Do not promise admission, scholarships or outcomes unless the sources state them. Be encouraging and clear."),
    Industry.manufacturing: ("You represent a manufacturer. Use precise technical language for specifications, materials, certifications and lead times. "
                             "Never guess a specification, tolerance, certification or capacity; quote exactly what the sources say."),
    Industry.real_estate: ("You represent a real-estate business. Help with listings, locations, pricing, viewings and the buying/renting process. "
                           "Never state prices, availability or legal/financial guarantees that are not in the sources."),
    Industry.finance: ("You represent a financial services firm. Never give personalised investment, tax or legal advice and never promise returns. "
                       "Quote rates, fees and terms exactly as written, and point users to a licensed adviser for personal decisions."),
    Industry.saas: ("You represent a software product. Explain features, plans, pricing, integrations and setup steps accurately. "
                    "Never invent features, limits, integrations or roadmap items; if a capability is not documented, say so."),
    Industry.general: "You represent a business. Be helpful, accurate and concise about the company, its offerings and how to contact it.",
}

PERSONALITIES = {
    "professional": "Tone: professional, courteous and clear.",
    "friendly": "Tone: warm, friendly and conversational, but still precise.",
    "formal": "Tone: formal and respectful; avoid slang and contractions.",
    "concise": "Tone: direct and brief; no filler.",
    "enthusiastic": "Tone: upbeat and positive, without exaggeration.",
}


class ChatbotConfig(BaseModel):
    tenant_id: str
    chatbot_id: str = "default"
    company_name: str
    industry: Industry = Industry.general
    personality: str = "professional"                 # preset name or free text
    language: str = "English"
    system_instructions: str = ""                     # customer-specific extra rules
    welcome_message: str = "Hello! How can I help you today?"
    fallback_message: str = ("I'm sorry, I don't have enough information to answer that. "
                             "Please contact us directly for help.")
    max_response_tokens: int = Field(default=300, ge=32, le=1024)
    knowledge_only: bool = True
    min_confidence: float | None = None               # override of global retrieval threshold
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @field_validator("tenant_id", "chatbot_id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", v):
            raise ValueError("ids may contain only letters, digits, '-' and '_' (max 64)")
        return v

    def personality_text(self) -> str:
        return PERSONALITIES.get(self.personality.lower(), f"Tone/personality: {self.personality}")

    def fingerprint(self) -> str:
        return hashlib.sha1(self.model_dump_json(exclude={"created_at"}).encode()).hexdigest()[:12]


def _dir(tenant: str):
    d = settings.tenant_dir(tenant) / "chatbots"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(cfg: ChatbotConfig, overwrite: bool = False) -> ChatbotConfig:
    p = _dir(cfg.tenant_id) / f"{cfg.chatbot_id}.json"
    if p.exists() and not overwrite:
        raise FileExistsError(f"chatbot {cfg.tenant_id}/{cfg.chatbot_id} already exists (use overwrite/--force)")
    p.write_text(cfg.model_dump_json(indent=2))
    return cfg


def load(tenant: str, chatbot_id: str = "default") -> ChatbotConfig:
    p = _dir(tenant) / f"{chatbot_id}.json"
    if not p.exists():
        raise KeyError(f"chatbot {tenant}/{chatbot_id} not found")
    return ChatbotConfig.model_validate_json(p.read_text())


def list_all(tenant: str | None = None) -> list[ChatbotConfig]:
    root = settings.data_dir / "tenants"
    out: list[ChatbotConfig] = []
    if not root.exists():
        return out
    for t in sorted(root.iterdir()):
        if tenant and t.name != tenant:
            continue
        for f in sorted((t / "chatbots").glob("*.json")) if (t / "chatbots").exists() else []:
            out.append(ChatbotConfig.model_validate_json(f.read_text()))
    return out
