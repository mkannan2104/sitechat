"""OpenAI-compatible inference server backed by MLX (Apple Silicon GPU).

Endpoints: GET /health, GET /v1/models, POST /v1/chat/completions (stream + non-stream).
The RAG/app layers only speak this protocol, so vLLM can replace this process later
by changing CHATBOT_AI_LLM_BASE_URL.
"""
from __future__ import annotations
import asyncio, json, logging, time, uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from ..config import settings
from ..models import manager

log = logging.getLogger("chatbot_ai.inference")


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: Optional[str] = None
    messages: list[ChatMessage]
    max_tokens: Optional[int] = 512
    temperature: float = 0.2
    top_p: float = 0.9
    stream: bool = False


class Engine:
    """Owns the model. All MLX work happens on ONE thread (MLX streams are thread-local)."""

    def __init__(self) -> None:
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mlx")
        self.model = None
        self.tokenizer = None
        self.loaded_at: float | None = None
        self.requests = 0
        self.last_stats: dict[str, Any] = {}

    def _load(self) -> None:
        from mlx_lm import load
        path = manager.local_path(settings.llm_repo)
        if not manager.is_downloaded(settings.llm_repo):
            raise RuntimeError(f"LLM not downloaded: run `chatbot-ai models download` ({path})")
        t = time.time()
        self.model, self.tokenizer = load(str(path))
        self.loaded_at = time.time()
        log.info("LLM loaded in %.1fs from %s", time.time() - t, path)

    async def start(self) -> None:
        await asyncio.get_running_loop().run_in_executor(self.pool, self._load)

    def _prompt(self, messages: list[dict]) -> str:
        return self.tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)

    def _generate(self, messages, max_tokens, temperature, top_p, emit):
        """Runs on the MLX thread. emit(text_piece) is called per token; returns final stats."""
        import mlx.core as mx
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler
        sampler = make_sampler(temp=temperature, top_p=top_p)
        prompt = self._prompt(messages)
        last = None
        for resp in stream_generate(self.model, self.tokenizer, prompt, max_tokens=max_tokens, sampler=sampler):
            last = resp
            if resp.text:
                emit(resp.text)
        stats = {"prompt_tokens": last.prompt_tokens if last else 0,
                 "completion_tokens": last.generation_tokens if last else 0,
                 "finish_reason": (last.finish_reason if last and last.finish_reason else "stop"),
                 "prompt_tps": round(last.prompt_tps, 1) if last else 0,
                 "generation_tps": round(last.generation_tps, 1) if last else 0,
                 "peak_memory_gb": round(mx.get_peak_memory() / 1e9, 2)}
        return stats

    async def stream(self, req: ChatRequest):
        """Async generator yielding ('delta', text) then ('done', stats)."""
        loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue()
        max_tokens = min(req.max_tokens or 512, settings.inference_max_tokens_cap)
        msgs = [m.model_dump() for m in req.messages]

        def work():
            try:
                stats = self._generate(msgs, max_tokens, req.temperature, req.top_p,
                                       lambda t: loop.call_soon_threadsafe(q.put_nowait, ("delta", t)))
                loop.call_soon_threadsafe(q.put_nowait, ("done", stats))
            except Exception as e:  # surfaced to the client
                log.exception("generation failed")
                loop.call_soon_threadsafe(q.put_nowait, ("error", str(e)))

        self.requests += 1
        fut = loop.run_in_executor(self.pool, work)   # single worker => requests queue up safely
        while True:
            kind, val = await q.get()
            if kind == "delta":
                yield kind, val
            else:
                if kind == "done":
                    self.last_stats = val
                yield kind, val
                break
        await fut


engine = Engine()
app = FastAPI(title="chatbot-ai inference (MLX)")


def check_key(authorization: str | None = Header(default=None)) -> None:
    if authorization != f"Bearer {settings.llm_api_key}":
        raise HTTPException(401, "invalid inference api key")


@app.on_event("startup")
async def _startup() -> None:
    await engine.start()


@app.get("/health")
async def health():
    return {"status": "ok" if engine.model is not None else "loading", "model": settings.llm_model_name,
            "repo": settings.llm_repo, "requests": engine.requests, "last_stats": engine.last_stats}


@app.get("/v1/models", dependencies=[Depends(check_key)])
async def models():
    return {"object": "list", "data": [{"id": settings.llm_model_name, "object": "model", "owned_by": "local-mlx"}]}


@app.post("/v1/chat/completions", dependencies=[Depends(check_key)])
async def chat(req: ChatRequest):
    if engine.model is None:
        raise HTTPException(503, "model still loading")
    cid, created = f"chatcmpl-{uuid.uuid4().hex[:24]}", int(time.time())
    model_name = settings.llm_model_name

    if not req.stream:
        text, stats = "", {}
        async for kind, val in engine.stream(req):
            if kind == "delta":
                text += val
            elif kind == "done":
                stats = val
            else:
                raise HTTPException(500, val)
        return {"id": cid, "object": "chat.completion", "created": created, "model": model_name,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                             "finish_reason": stats.get("finish_reason", "stop")}],
                "usage": {"prompt_tokens": stats.get("prompt_tokens", 0),
                          "completion_tokens": stats.get("completion_tokens", 0),
                          "total_tokens": stats.get("prompt_tokens", 0) + stats.get("completion_tokens", 0)},
                "x_stats": stats}

    async def sse():
        def chunk(delta, finish=None):
            return "data: " + json.dumps({"id": cid, "object": "chat.completion.chunk", "created": created,
                                          "model": model_name,
                                          "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"
        yield chunk({"role": "assistant", "content": ""})
        async for kind, val in engine.stream(req):
            if kind == "delta":
                yield chunk({"content": val})
            elif kind == "done":
                yield chunk({}, val.get("finish_reason", "stop"))
            else:
                yield "data: " + json.dumps({"error": {"message": val}}) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(sse(), media_type="text/event-stream")


def main() -> None:
    import uvicorn
    from ..logging_setup import setup_logging
    setup_logging("inference")
    uvicorn.run(app, host=settings.inference_host, port=settings.inference_port, log_level="info")


if __name__ == "__main__":
    main()
