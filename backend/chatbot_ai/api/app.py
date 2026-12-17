"""FastAPI application: RAG + management API. NestJS/any HTTP client can consume it (OpenAPI at /docs)."""
from __future__ import annotations
import asyncio, json, logging, re, time, uuid
from contextlib import asynccontextmanager
from typing import Optional
import psutil
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from ..chatbots import config as cb
from ..chatbots.config import ChatbotConfig
from ..config import settings
from ..crawler.engine import CrawlConfig, crawl
from ..embedding.embedder import embedder
from ..inference.client import LLMClient
from ..jobs.manager import JobManager
from ..jobs.site_builder import build_site, tenant_for_url
from ..logging_setup import setup_logging
from ..models import manager as models
from ..processing.processor import process_tenant
from ..rag.engine import RAGEngine
from ..vectorstore.indexer import index_tenant
from ..vectorstore.store import VectorStore
from ..platform import auth_api, chatbots_api, widget_api
from ..platform.db import init_db
from .auth import Principal, authenticate
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler

log = logging.getLogger("chatbot_ai.api")
state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging("api")
    state["jobs"] = JobManager()
    state["llm"] = LLMClient()
    state["store"] = VectorStore()
    state["engine"] = RAGEngine(state["llm"], state["store"])
    widget_api.runtime["engine"] = state["engine"]
    init_db()
    state["started"] = time.time()
    state["requests"] = 0
    try:                                      # warm the embedding model so the first user request is fast
        await asyncio.to_thread(embedder.embed_query, "warmup")
    except Exception as e:
        log.warning("embedding warmup failed: %s", e)
    if settings.require_auth and settings.api_keys == "dev-api-key-change-me":
        log.warning("USING THE DEFAULT API KEY - set CHATBOT_AI_API_KEYS before exposing this server")
    yield


app = FastAPI(title="chatbot-ai", version="0.1.0", lifespan=lifespan)


app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                   allow_methods=["*"], allow_headers=["*"], allow_credentials=False)


@app.middleware("http")
async def access_log(request: Request, call_next):
    t = time.perf_counter()
    state["requests"] = state.get("requests", 0) + 1
    try:
        resp = await call_next(request)
    except Exception:
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"error": "internal server error"}, status_code=500)
    log.info("%s %s -> %s (%.0f ms)", request.method, request.url.path, resp.status_code, (time.perf_counter() - t) * 1000)
    return resp


app.include_router(auth_api.router)
app.include_router(chatbots_api.router)
app.include_router(widget_api.router)


@app.exception_handler(RequestValidationError)
async def _validation(request: Request, e: RequestValidationError):
    """Platform endpoints return one human-readable message; legacy endpoints keep FastAPI's default shape."""
    if not request.url.path.startswith(("/api/", "/widget/")):
        return await request_validation_exception_handler(request, e)
    errs = e.errors()
    first = errs[0] if errs else {}
    field = str(first.get("loc", ["", ""])[-1])
    label = FIELD_LABELS.get(field, "details you entered")
    if first.get("type") == "value_error":                 # our own validators already speak plainly
        detail = str(first.get("msg", "")).removeprefix("Value error, ")
    elif first.get("type") == "missing":
        detail = f"Please fill in the {label}."
    else:
        detail = f"Please check the {label}."
    return JSONResponse({"detail": detail, "errors": jsonable(errs)}, status_code=422)


# names shown to people instead of internal field names
FIELD_LABELS = {"website_url": "website address", "name": "name", "email": "email address", "password": "password",
                "new_password": "new password", "current_password": "current password", "code": "code",
                "max_pages": "page limit", "industry": "industry", "personality": "tone of voice", "language": "language",
                "color": "colour", "title": "title", "subtitle": "subtitle", "welcome_message": "welcome message",
                "fallback_message": "reply for unknown answers", "instructions": "instructions", "max_tokens": "answer length",
                "allowed_domains": "allowed websites", "conversion_rules": "conversion rules", "value": "rule value",
                "message": "message", "subject": "subject", "cron": "schedule", "type": "schedule", "days": "days",
                "time": "time", "timezone": "time zone", "position": "position", "visitor_id": "page"}


def jsonable(errs):
    return [{"loc": [str(x) for x in er.get("loc", [])], "msg": str(er.get("msg", ""))} for er in errs]


@app.exception_handler(ValueError)
async def _value_error(_, e: ValueError):
    return JSONResponse({"error": str(e)}, status_code=400)


@app.exception_handler(KeyError)
async def _key_error(_, e: KeyError):
    return JSONResponse({"error": str(e).strip("'\"")}, status_code=404)


@app.exception_handler(FileNotFoundError)
async def _nf(_, e):
    return JSONResponse({"error": str(e)}, status_code=409)


ID = r"^[A-Za-z0-9_-]{1,64}$"


class CrawlRequest(BaseModel):
    tenant_id: str = Field(pattern=ID)
    url: str
    max_pages: int = Field(default=100, ge=1, le=2000)
    max_depth: int = Field(default=4, ge=0, le=12)
    concurrency: int = Field(default=4, ge=1, le=16)
    delay: float = Field(default=0.5, ge=0, le=30)
    use_browser: bool = True
    allow_subdomains: bool = False

    @field_validator("url")
    @classmethod
    def _u(cls, v):
        if not re.match(r"^https?://", v):
            raise ValueError("url must start with http:// or https://")
        return v


class TenantReq(BaseModel):
    tenant_id: str = Field(pattern=ID)
    chatbot_id: str = Field(default="default", pattern=ID)


class Msg(BaseModel):
    role: str
    content: str


class ChatReq(BaseModel):
    tenant_id: str = Field(pattern=ID)
    chatbot_id: str = Field(default="default", pattern=ID)
    message: str = Field(min_length=1, max_length=4000)
    history: list[Msg] = []


# ---------------------------------------------------------------- health / models
@app.get("/health")
async def health():
    llm_ok = await state["llm"].healthy()
    try:
        q_ok = bool(await asyncio.to_thread(state["store"].client.get_collections))
    except Exception:
        q_ok = False
    ok = llm_ok and q_ok
    return JSONResponse({"status": "ok" if ok else "degraded", "llm_endpoint": llm_ok, "qdrant": q_ok,
                         "uptime_s": round(time.time() - state["started"])}, status_code=200 if ok else 503)


@app.get("/models")
@app.get("/v1/models")
async def list_models(p: Principal = Depends(authenticate)):
    return {"object": "list", "llm_endpoint": settings.llm_base_url,
            "data": [{"id": settings.llm_model_name, "object": "model", "owned_by": "local"}],
            "local_models": models.list_models()}


@app.get("/status")
async def status(p: Principal = Depends(authenticate)):
    vm, proc = psutil.virtual_memory(), psutil.Process()
    return {"requests": state["requests"], "in_flight_chats": state["engine"].in_flight, "cache": state["engine"].cache.stats(),
            "api_process_rss_mb": round(proc.memory_info().rss / 1e6), "system_ram_used_pct": vm.percent,
            "system_ram_available_gb": round(vm.available / 1e9, 1), "vectors_total": await asyncio.to_thread(state["store"].total_points)}


# ---------------------------------------------------------------- crawl / knowledge jobs
@app.post("/crawl", status_code=202)
async def start_crawl(req: CrawlRequest, p: Principal = Depends(authenticate)):
    p.check_tenant(req.tenant_id)
    cfg = CrawlConfig(max_pages=req.max_pages, max_depth=req.max_depth, concurrency=req.concurrency, delay=req.delay,
                      use_browser=req.use_browser, allow_subdomains=req.allow_subdomains)

    async def run(progress):
        rep = await crawl(req.url, req.tenant_id, cfg, on_progress=progress)
        return {k: v for k, v in rep.items() if k not in ("pages", "skipped")}
    job = state["jobs"].submit("crawl", req.tenant_id, run, req.model_dump())
    return {"job_id": job["job_id"], "status": job["status"], "status_url": f"/crawl/status/{job['job_id']}"}


def _job(job_id: str, p: Principal):
    job = state["jobs"].get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    p.check_tenant(job["tenant_id"])          # a key can only see its own tenants' jobs
    return job


@app.get("/crawl/status/{job_id}")
@app.get("/jobs/{job_id}")
async def job_status(job_id: str, p: Principal = Depends(authenticate)):
    return _job(job_id, p)


@app.post("/knowledge/process", status_code=202)
async def knowledge_process(req: TenantReq, p: Principal = Depends(authenticate)):
    p.check_tenant(req.tenant_id)
    async def run(progress):
        return await process_tenant(req.tenant_id, state["llm"], progress=lambda i, n, u: progress({"done": i, "total": n, "last": u}))
    job = state["jobs"].submit("process", req.tenant_id, run, req.model_dump())
    return {"job_id": job["job_id"], "status": job["status"], "status_url": f"/jobs/{job['job_id']}"}


@app.post("/knowledge/index", status_code=202)
async def knowledge_index(req: TenantReq, p: Principal = Depends(authenticate)):
    p.check_tenant(req.tenant_id)
    async def run(progress):
        return await asyncio.to_thread(index_tenant, req.tenant_id, req.chatbot_id, state["store"])
    job = state["jobs"].submit("index", req.tenant_id, run, req.model_dump())
    return {"job_id": job["job_id"], "status": job["status"], "status_url": f"/jobs/{job['job_id']}"}


# ---------------------------------------------------------------- one-click site -> chatbot
class SiteRequest(BaseModel):
    url: str
    max_pages: Optional[int] = Field(default=None, ge=1, le=500)

    @field_validator("url")
    @classmethod
    def _u(cls, v: str):
        from urllib.parse import urlparse
        v = v.strip()
        if not re.match(r"^https?://", v, re.I) or not urlparse(v).hostname or " " in v:
            raise ValueError("Enter a full website address starting with http:// or https://")
        return v


@app.post("/sites", status_code=202)
async def create_site(req: SiteRequest, p: Principal = Depends(authenticate)):
    """Crawl -> index -> process -> create endpoint -> generate script, as one tracked background job."""
    if not p.is_admin:
        raise HTTPException(403, "creating sites requires an admin API key")
    tenant = tenant_for_url(req.url)
    for jid, task in state["jobs"].tasks.items():                 # one build per site at a time
        j = state["jobs"].get(jid)
        if j and j["kind"] == "site" and j["tenant_id"] == tenant and not task.done():
            return {"job_id": jid, "tenant_id": tenant, "status": j["status"], "already_running": True,
                    "events_url": f"/sites/{jid}/events"}

    async def run(progress):
        return await build_site(req.url, tenant, progress, state["store"], state["llm"], max_pages=req.max_pages)
    job = state["jobs"].submit("site", tenant, run, {"url": req.url})
    return {"job_id": job["job_id"], "tenant_id": tenant, "status": job["status"], "events_url": f"/sites/{job['job_id']}/events"}


@app.get("/sites/{job_id}")
async def site_status(job_id: str, p: Principal = Depends(authenticate)):
    return _job(job_id, p)


@app.get("/sites/{job_id}/events")
async def site_events(job_id: str, request: Request, p: Principal = Depends(authenticate)):
    """Server-Sent Events: a full state snapshot on connect and on every change, then a final event. A reconnect
    (EventSource does this automatically) simply receives the current snapshot again."""
    _job(job_id, p)

    async def gen():
        jobs = state["jobs"]
        hist = jobs.history.get(job_id, [])
        cursor = max(0, len(hist) - 1)                      # a (re)connect starts from the CURRENT state, then every later change
        idle = 0
        while True:
            if await request.is_disconnected():
                return
            hist = jobs.history.get(job_id, [])
            sent = False
            while cursor < len(hist):                       # every snapshot, in order: fast stages are never skipped
                view = {"job_id": job_id, "status": "running", "error": None, "stages": hist[cursor].get("stages", []), "result": None}
                cursor += 1; sent = True
                yield f"event: state\ndata: {json.dumps(view, ensure_ascii=False)}\n\n"
            job = jobs.get(job_id)
            if job is None:
                yield _sse({"error": "job not found"}); return
            if job["status"] in ("completed", "failed") and cursor >= len(jobs.history.get(job_id, [])):
                view = {"job_id": job_id, "status": job["status"], "error": job["error"],
                        "stages": job["progress"].get("stages", []), "result": job["result"] if job["status"] == "completed" else None}
                yield f"event: state\ndata: {json.dumps(view, ensure_ascii=False)}\n\nevent: end\ndata: {{}}\n\n"
                return
            idle = 0 if sent else idle + 1
            if idle and idle % 30 == 0:
                yield ": keep-alive\n\n"
            await asyncio.sleep(0.1)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------- chatbots
@app.get("/chatbots")
async def chatbots(tenant_id: Optional[str] = Query(default=None, pattern=ID), p: Principal = Depends(authenticate)):
    if tenant_id:
        p.check_tenant(tenant_id)
    elif not p.is_admin:
        raise HTTPException(400, "tenant_id is required for tenant-scoped keys")
    return {"chatbots": [c.model_dump() for c in cb.list_all(tenant_id)]}


@app.post("/chatbots", status_code=201)
async def create_chatbot(cfg: ChatbotConfig, overwrite: bool = False, p: Principal = Depends(authenticate)):
    p.check_tenant(cfg.tenant_id)
    try:
        cb.save(cfg, overwrite=overwrite)
    except FileExistsError as e:
        raise HTTPException(409, str(e))
    return cfg.model_dump()


# ---------------------------------------------------------------- chat
def _guard(engine: RAGEngine):
    if engine.in_flight >= 32:
        raise HTTPException(429, "server busy, retry shortly", headers={"Retry-After": "2"})


@app.post("/chat")
async def chat(req: ChatReq, p: Principal = Depends(authenticate)):
    p.check_tenant(req.tenant_id)
    _guard(state["engine"])
    r = await state["engine"].chat(req.tenant_id, req.chatbot_id, req.message, [m.model_dump() for m in req.history])
    return {"tenant_id": req.tenant_id, "chatbot_id": req.chatbot_id, **r.dict()}


class BotReq(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[Msg] = []


@app.post("/bot/{tenant_id}")
@app.post("/bot/{tenant_id}/{chatbot_id}")
async def bot(tenant_id: str, req: BotReq, chatbot_id: str = "default", p: Principal = Depends(authenticate)):
    """Per-chatbot URL for quick testing (Postman/curl): body is just {"message": "..."}."""
    if not re.match(ID, tenant_id) or not re.match(ID, chatbot_id):
        raise HTTPException(400, "invalid id")
    p.check_tenant(tenant_id)
    _guard(state["engine"])
    r = await state["engine"].chat(tenant_id, chatbot_id, req.message, [m.model_dump() for m in req.history])
    return {"answer": r.answer, "sources": r.sources, "grounded": r.grounded, "fallback": r.fallback}


def _sse(obj) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


@app.post("/chat/stream")
async def chat_stream(req: ChatReq, p: Principal = Depends(authenticate)):
    p.check_tenant(req.tenant_id)
    _guard(state["engine"])
    cb.load(req.tenant_id, req.chatbot_id)            # fail with 404 before the stream starts

    async def gen():
        try:
            async for ev in state["engine"].chat_stream(req.tenant_id, req.chatbot_id, req.message,
                                                        [m.model_dump() for m in req.history]):
                yield _sse(ev)
        except Exception as e:
            log.exception("stream failed")
            yield _sse({"type": "error", "message": str(e)})
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class OAIReq(BaseModel):
    model: str                       # "<tenant_id>/<chatbot_id>" (chatbot optional -> "default")
    messages: list[Msg]
    stream: bool = False


@app.post("/v1/chat/completions")
async def openai_chat(req: OAIReq, p: Principal = Depends(authenticate)):
    """OpenAI-compatible wrapper: model = 'tenant/chatbot'. Lets any OpenAI SDK talk to a tenant's grounded chatbot."""
    tenant, _, bot = req.model.partition("/")
    bot = bot or "default"
    if not re.match(ID, tenant) or not re.match(ID, bot):
        raise HTTPException(400, "model must look like '<tenant_id>/<chatbot_id>'")
    p.check_tenant(tenant)
    users = [m for m in req.messages if m.role == "user"]
    if not users:
        raise HTTPException(400, "no user message")
    question, history = users[-1].content, [m.model_dump() for m in req.messages[:-1] if m.role in ("user", "assistant")]
    cid, created = f"chatcmpl-{uuid.uuid4().hex[:20]}", int(time.time())
    if not req.stream:
        r = await state["engine"].chat(tenant, bot, question, history)
        return {"id": cid, "object": "chat.completion", "created": created, "model": req.model,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": r.answer}, "finish_reason": "stop"}],
                "sources": r.sources, "grounded": r.grounded}
    cb.load(tenant, bot)

    async def gen():
        def chunk(d, fin=None, **extra):
            return _sse({"id": cid, "object": "chat.completion.chunk", "created": created, "model": req.model,
                         "choices": [{"index": 0, "delta": d, "finish_reason": fin}], **extra})
        yield chunk({"role": "assistant", "content": ""})
        async for ev in state["engine"].chat_stream(tenant, bot, question, history):
            if ev["type"] == "token":
                yield chunk({"content": ev["text"]})
            elif ev["type"] == "done":
                yield chunk({}, "stop", sources=ev.get("sources", []), grounded=ev.get("grounded"))
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


def main():
    import uvicorn
    uvicorn.run(app, host=settings.api_host, port=settings.api_port, log_level="warning")


if __name__ == "__main__":
    main()
