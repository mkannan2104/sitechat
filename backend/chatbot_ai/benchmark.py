"""Measured benchmarks only. Everything reported here is timed on the machine that runs it."""
from __future__ import annotations
import asyncio, json, platform, statistics, time
from datetime import datetime, timezone
import httpx, psutil
from .config import settings
from .embedding.embedder import embedder
from .inference.client import LLMClient
from .vectorstore.store import VectorStore

PROMPT_LONG = "Summarise the following in one sentence. " + ("Solar panels convert sunlight into electricity using photovoltaic cells. " * 60)


async def _stream_once(llm: LLMClient, prompt: str, max_tokens: int):
    t0, first, n = time.perf_counter(), None, 0
    async for piece in llm.stream([{"role": "user", "content": prompt}], max_tokens=max_tokens, temperature=0.0):
        if first is None:
            first = time.perf_counter() - t0
        n += 1
    total = time.perf_counter() - t0
    return first or total, n, total


async def run(tenant: str | None, chatbot: str = "default", questions: list[str] | None = None) -> dict:
    llm = LLMClient()
    out: dict = {"timestamp": datetime.now(timezone.utc).isoformat(), "machine": platform.platform(),
                 "ram_total_gb": round(psutil.virtual_memory().total / 1e9, 1), "llm_model": settings.llm_repo}
    # -- LLM raw generation
    await _stream_once(llm, "Say OK.", 4)                                         # warm-up (not counted)
    runs = [await _stream_once(llm, "Explain in about 120 words how rooftop solar panels work.", 160) for _ in range(3)]
    ttft = [r[0] for r in runs]
    tps = [(r[1] - 1) / max(r[2] - r[0], 1e-6) for r in runs]                     # chunks/s ~ tokens/s (1 chunk ~ 1 token)
    out["llm_generation"] = {"runs": 3, "ttft_s_median": round(statistics.median(ttft), 3),
                             "decode_chunks_per_s_median": round(statistics.median(tps), 1)}
    async with httpx.AsyncClient(timeout=120) as c:            # exact tokens/s as measured by the inference server itself
        r = await c.post(f"{llm.base_url}/chat/completions", headers=llm.headers, json={
            "model": llm.model, "max_tokens": 200, "temperature": 0, "messages": [{"role": "user", "content": PROMPT_LONG}]})
        xs = r.json().get("x_stats")
        if xs:
            out["llm_server_reported"] = {"prompt_tokens": xs["prompt_tokens"], "prompt_tokens_per_s": xs["prompt_tps"],
                                          "completion_tokens": xs["completion_tokens"], "generation_tokens_per_s": xs["generation_tps"]}
    long = await _stream_once(llm, PROMPT_LONG, 40)
    out["llm_long_prompt_ttft_s"] = round(long[0], 3)
    # -- LLM concurrency (server serialises on one GPU: throughput should hold, latency scales)
    t0 = time.perf_counter()
    res = await asyncio.gather(*[_stream_once(llm, "List three benefits of solar power.", 60) for _ in range(4)])
    wall = time.perf_counter() - t0
    out["llm_concurrency_4"] = {"wall_s": round(wall, 2), "total_chunks": sum(r[1] for r in res),
                                "aggregate_chunks_per_s": round(sum(r[1] for r in res) / wall, 1),
                                "slowest_request_s": round(max(r[2] for r in res), 2)}
    # -- embeddings
    texts = [f"Brightwave Solar installs rooftop panel systems number {i} in Austin Texas with a 25 year warranty." * 4 for i in range(256)]
    embedder.embed_documents(texts[:8])
    t0 = time.perf_counter(); embedder.embed_documents(texts, batch_size=64); dt = time.perf_counter() - t0
    out["embedding"] = {"texts": 256, "seconds": round(dt, 2), "texts_per_s": round(256 / dt, 1)}
    t0 = time.perf_counter()
    for _ in range(20):
        embedder.embed_query("how much does it cost?")
    out["embedding"]["query_ms_avg"] = round((time.perf_counter() - t0) / 20 * 1000, 1)
    # -- RAG end-to-end
    if tenant:
        from .rag.engine import RAGEngine
        store = VectorStore(); eng = RAGEngine(llm, store)
        vec = embedder.embed_query("warm")
        t0 = time.perf_counter()
        for _ in range(20):
            store.search(tenant, chatbot, vec, 12)
        out["vector_search_ms_avg"] = round((time.perf_counter() - t0) / 20 * 1000, 1)
        out["vectors_in_chatbot"] = store.count(tenant, chatbot)
        qs = questions or ["What services do you offer?", "How can I contact you?", "What are your prices?"]
        lat, ttfts = [], []
        for q in qs:
            eng.cache.d.clear()
            t0 = time.perf_counter(); r = await eng.chat(tenant, chatbot, q); lat.append(time.perf_counter() - t0)
        for q in qs:                                           # streaming first-token latency
            t0 = time.perf_counter()
            async for ev in eng.chat_stream(tenant, chatbot, q + " "):
                if ev["type"] in ("token", "replace"):
                    ttfts.append(time.perf_counter() - t0); break
            async for _ in eng.chat_stream(tenant, chatbot, q + " "):
                pass
        eng.cache.d.clear()
        t0 = time.perf_counter(); cold_r = await eng.chat(tenant, chatbot, qs[0]); cold = time.perf_counter() - t0
        t0 = time.perf_counter(); warm_r = await eng.chat(tenant, chatbot, qs[0]); cached = time.perf_counter() - t0
        assert warm_r.cached and not cold_r.cached, "cache benchmark invalid"
        out["rag_e2e"] = {"questions": len(qs), "latency_s_median": round(statistics.median(lat), 2), "latency_s_max": round(max(lat), 2),
                          "stream_first_token_s_median": round(statistics.median(ttfts), 2) if ttfts else None,
                          "uncached_same_question_s": round(cold, 2), "cached_repeat_ms": round(cached * 1000, 2)}
        t0 = time.perf_counter()
        eng.cache.d.clear()
        await asyncio.gather(*[eng.chat(tenant, chatbot, f"{q} (variant {i})") for i, q in enumerate(qs * 2)])
        out["rag_concurrent_6"] = {"wall_s": round(time.perf_counter() - t0, 2)}
    # -- memory
    vm = psutil.virtual_memory()
    out["memory"] = {"system_used_pct": vm.percent, "system_available_gb": round(vm.available / 1e9, 1)}
    try:
        h = httpx.get(settings.llm_base_url.rstrip("/").removesuffix("/v1") + "/health", timeout=3).json()
        out["memory"]["mlx_peak_gb"] = h.get("last_stats", {}).get("peak_memory_gb")
    except Exception:
        pass
    for p in psutil.process_iter(["pid", "cmdline", "memory_info"]):
        cl = " ".join(p.info["cmdline"] or [])
        if "chatbot_ai.inference.mlx_server" in cl:
            out["memory"]["inference_server_rss_mb"] = round(p.info["memory_info"].rss / 1e6)
        if "chatbot_ai.api.app" in cl:
            out["memory"]["api_server_rss_mb"] = round(p.info["memory_info"].rss / 1e6)
    d = settings.data_dir / "benchmarks"; d.mkdir(exist_ok=True)
    (d / f"bench_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json").write_text(json.dumps(out, indent=2))
    return out
