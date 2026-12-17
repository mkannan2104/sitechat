"""Provider-agnostic OpenAI-compatible client. Works against the local MLX server or vLLM/any /v1 endpoint."""
from __future__ import annotations
import json
from typing import AsyncIterator
import httpx
from ..config import settings


class LLMClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, model: str | None = None,
                 timeout: float = 300.0):
        self.base_url = (base_url or settings.llm_base_url).rstrip("/")
        self.model = model or settings.llm_model_name
        self.headers = {"Authorization": f"Bearer {api_key or settings.llm_api_key}"}
        self.timeout = timeout

    def _body(self, messages, max_tokens, temperature, stream):
        return {"model": self.model, "messages": messages, "max_tokens": max_tokens,
                "temperature": temperature, "stream": stream}

    async def chat(self, messages: list[dict], max_tokens: int = 512, temperature: float = 0.2) -> str:
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            r = await c.post(f"{self.base_url}/chat/completions", headers=self.headers,
                             json=self._body(messages, max_tokens, temperature, False))
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

    async def stream(self, messages: list[dict], max_tokens: int = 512, temperature: float = 0.2) -> AsyncIterator[str]:
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            async with c.stream("POST", f"{self.base_url}/chat/completions", headers=self.headers,
                                json=self._body(messages, max_tokens, temperature, True)) as r:
                r.raise_for_status()
                async for line in r.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data = line[6:]
                    if data == "[DONE]":
                        return
                    obj = json.loads(data)
                    if "error" in obj:
                        raise RuntimeError(obj["error"]["message"])
                    piece = obj["choices"][0]["delta"].get("content")
                    if piece:
                        yield piece

    async def healthy(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                r = await c.get(f"{self.base_url}/models", headers=self.headers)
                return r.status_code == 200
        except Exception:
            return False
