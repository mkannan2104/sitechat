"""RAG engine: retrieve -> (rerank) -> confidence gate -> grounded generation. Knows nothing about MLX/vLLM:
it only talks to an OpenAI-compatible LLMClient."""
from __future__ import annotations
import asyncio, json, logging, re, time
from dataclasses import dataclass, field, asdict
from typing import AsyncIterator
from ..chatbots import config as cb
from ..chatbots.config import ChatbotConfig
from ..config import settings
from ..embedding.embedder import embedder, reranker
from ..inference.client import LLMClient
from ..vectorstore.store import Hit, VectorStore
from .cache import TTLCache
from .prompts import NO_ANSWER, system_prompt, user_prompt

log = logging.getLogger("chatbot_ai.rag")
_SMALLTALK = {"hi", "hii", "hiii", "hello", "hey", "heya", "hola", "yo", "good", "morning", "afternoon", "evening", "night",
              "greetings", "thanks", "thank", "you", "thx", "ty", "bye", "goodbye", "ok", "okay", "cool", "great", "nice",
              "there", "how", "are", "is", "it", "going", "whats", "what's", "up", "sup", "doing", "u", "all", "team", "again",
              "welcome", "so", "much", "very", "have", "a", "day", "see", "later", "hope", "well", "fine", "and"}


class _Greeting:
    """True for short messages made ONLY of greeting/small-talk words ('Hi, Good morning', 'hello there', 'thanks!')."""
    def match(self, text: str) -> bool:
        words = re.findall(r"[a-z']+", text.lower())
        return 0 < len(words) <= 8 and all(w in _SMALLTALK for w in words) and \
            any(w in {"hi", "hii", "hiii", "hello", "hey", "heya", "hola", "yo", "good", "greetings", "thanks", "thank", "thx", "ty", "bye", "goodbye", "sup", "whats", "what's"} for w in words)


GREETING = _Greeting()


class CiteStripper:
    """Removes '[n]' citation markers from a token stream even when the marker is split across tokens."""
    PARTIAL = re.compile(r"\s*\[\d*$")

    def __init__(self):
        self.pending = ""

    def feed(self, piece: str) -> str:
        text = self.pending + piece
        m = self.PARTIAL.search(text)
        self.pending = text[m.start():] if m else ""
        text = text[:m.start()] if m else text
        return re.sub(r"\s*\[\d+\]", "", text)

    def flush(self) -> str:
        out, self.pending = re.sub(r"\s*\[\d+\]", "", self.pending), ""
        return out


@dataclass
class ChatResult:
    answer: str
    sources: list[dict] = field(default_factory=list)
    grounded: bool = False
    fallback: bool = False
    confidence: float = 0.0
    cached: bool = False
    reason: str = ""
    timings_ms: dict = field(default_factory=dict)

    def dict(self):
        return asdict(self)


class RAGEngine:
    def __init__(self, llm: LLMClient | None = None, store: VectorStore | None = None, max_concurrent: int = 6):
        self.llm = llm or LLMClient()
        self.store = store or VectorStore()
        self.cache = TTLCache(settings.cache_size)
        self.sem = asyncio.Semaphore(max_concurrent)
        self.in_flight = 0

    # ---------- retrieval ----------
    def _retrieval_query(self, question: str, history: list[dict]) -> str:
        """Follow-ups like 'and how much is it?' get the previous user turn prepended for retrieval only."""
        if history and len(question.split()) < 9:
            prev = [m["content"] for m in history if m.get("role") == "user"]
            if prev:
                return f"{prev[-1]} {question}"
        return question

    INTERROG = re.compile(r"^(what|who|whom|whose|where|when|why|how|which|do|does|did|is|are|can|could|will|would|"
                          r"should|has|have|tell me|give me|list)\b", re.I)

    @classmethod
    def split_query(cls, q: str) -> list[str]:
        """Compound questions ('X, and who leads Y?') are searched clause by clause as well as whole,
        because one embedding of a two-topic question matches neither topic well."""
        parts = [p.strip(" ,.;") for p in re.split(r"\?|;|,?\s+\band\b\s+|,\s+(?=(?:what|who|where|when|how|which)\b)", q, flags=re.I) if p and p.strip(" ,.;")]
        parts = [p for p in parts if len(p.split()) >= 3 and cls.INTERROG.match(p)]
        return parts if len(parts) >= 2 else []

    async def retrieve(self, cfg: ChatbotConfig, query: str) -> tuple[list[Hit], float]:
        queries = [query] + self.split_query(query)
        vecs = [await asyncio.to_thread(embedder.embed_query, q) for q in queries]
        results = [await asyncio.to_thread(self.store.search, cfg.tenant_id, cfg.chatbot_id, v, settings.retrieve_k) for v in vecs]
        if not results[0] and not any(results):
            return [], 0.0
        best = max((r[0].score for r in results if r), default=0.0)   # confidence = best cosine of ANY clause
        delta = settings.context_score_delta
        merged: dict[str, Hit] = {}
        for qi, res in enumerate(results):                              # per-clause floor, then union
            if not res:
                continue
            floor = res[0].score - delta
            for h in res[:max(2, settings.top_k // len(results) + 1)] if qi else res:
                if h.score >= floor and (qi == 0 or h.score >= self._threshold(cfg) * 0.9):
                    if h.id not in merged or h.score > merged[h.id].score:
                        merged[h.id] = h
        hits = sorted(merged.values(), key=lambda h: -h.score)
        if settings.use_reranker and len(hits) > 1:
            scores = await asyncio.to_thread(reranker.score, query, [h.text for h in hits])
            hits = [h for _, h in sorted(zip(scores, hits), key=lambda t: -t[0])]
        chosen, used = [], 0
        for h in hits[:settings.top_k]:
            if used + len(h.text) > settings.context_char_budget and chosen:
                break
            chosen.append(h); used += len(h.text)
        return chosen, best

    def _threshold(self, cfg: ChatbotConfig) -> float:
        return cfg.min_confidence if cfg.min_confidence is not None else settings.min_score

    def _index_version(self, cfg: ChatbotConfig) -> str:
        try:
            return str(self.store.count(cfg.tenant_id, cfg.chatbot_id))
        except Exception:
            return "?"

    # ---------- main ----------
    def _prepare_messages(self, cfg, question, history, hits, grounded):
        msgs = [{"role": "system", "content": system_prompt(cfg, grounded)}]
        for m in (history or [])[-6:]:
            if m.get("role") in ("user", "assistant") and m.get("content"):
                msgs.append({"role": m["role"], "content": str(m["content"])[:1200]})
        if grounded:
            msgs.append({"role": "user", "content": user_prompt(question, [{"url": h.url, "text": h.text} for h in hits])})
        else:
            msgs.append({"role": "user", "content": question})
        return msgs

    def _finalize(self, cfg, raw: str, hits: list[Hit], best: float, grounded: bool, t: dict) -> ChatResult:
        ans = raw.strip()
        if grounded and NO_ANSWER in ans.upper():          # sentinel anywhere = the model itself says it cannot answer
            return ChatResult(cfg.fallback_message, [], False, True, best, reason="model_declined", timings_ms=t)
        sources = []
        if grounded:
            cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", ans) if 0 < int(n) <= len(hits)})
            idxs = cited or [1]
            seen = set()
            for i in idxs:
                h = hits[i - 1]
                if h.url not in seen:
                    seen.add(h.url); sources.append({"url": h.url, "title": h.title, "score": round(h.score, 3)})
            ans = re.sub(r"\s*\[\d+\]", "", ans).strip()
        return ChatResult(ans, sources, grounded, False, best, reason="grounded" if grounded else "general", timings_ms=t)

    async def chat(self, tenant_id: str, chatbot_id: str, question: str, history: list[dict] | None = None) -> ChatResult:
        cfg = cb.load(tenant_id, chatbot_id)
        question = question.strip()
        if not question:
            raise ValueError("empty question")
        if len(question) > 2000:
            question = question[:2000]
        if GREETING.match(question) and not history:
            return ChatResult(cfg.welcome_message, reason="greeting")
        key = None
        if not history:
            key = (tenant_id, chatbot_id, cfg.fingerprint(), self._index_version(cfg), TTLCache.norm(question), settings.use_reranker)
            hit = self.cache.get(key)
            if hit:
                r = ChatResult(**{**hit.dict(), "cached": True}); r.timings_ms = {"total": 0}
                return r
        async with self.sem:
            self.in_flight += 1
            try:
                t0 = time.perf_counter()
                hits, best = await self.retrieve(cfg, self._retrieval_query(question, history or []))
                t1 = time.perf_counter()
                grounded = bool(hits) and best >= self._threshold(cfg)
                if not grounded and cfg.knowledge_only:
                    res = ChatResult(cfg.fallback_message, confidence=best, fallback=True, reason="low_retrieval_confidence",
                                     timings_ms={"retrieve": round((t1 - t0) * 1000), "total": round((t1 - t0) * 1000)})
                else:
                    msgs = self._prepare_messages(cfg, question, history, hits, grounded)
                    raw = await self.llm.chat(msgs, max_tokens=cfg.max_response_tokens, temperature=0.0)
                    t2 = time.perf_counter()
                    res = self._finalize(cfg, raw, hits, best, grounded,
                                         {"retrieve": round((t1 - t0) * 1000), "generate": round((t2 - t1) * 1000),
                                          "total": round((t2 - t0) * 1000)})
            finally:
                self.in_flight -= 1
        if key is not None:
            self.cache.put(key, res)
        return res

    async def chat_stream(self, tenant_id: str, chatbot_id: str, question: str,
                          history: list[dict] | None = None) -> AsyncIterator[dict]:
        """Yields {'type':'token','text'}... then {'type':'done', **ChatResult}. NO_ANSWER is intercepted before emission."""
        cfg = cb.load(tenant_id, chatbot_id)
        question = question.strip()[:2000]
        if not question:
            raise ValueError("empty question")
        if GREETING.match(question) and not history:
            r = ChatResult(cfg.welcome_message, reason="greeting")
            yield {"type": "token", "text": r.answer}; yield {"type": "done", **r.dict()}; return
        async with self.sem:
            self.in_flight += 1
            try:
                t0 = time.perf_counter()
                hits, best = await self.retrieve(cfg, self._retrieval_query(question, history or []))
                t1 = time.perf_counter()
                grounded = bool(hits) and best >= self._threshold(cfg)
                if not grounded and cfg.knowledge_only:
                    r = ChatResult(cfg.fallback_message, confidence=best, fallback=True, reason="low_retrieval_confidence",
                                   timings_ms={"retrieve": round((t1 - t0) * 1000)})
                    yield {"type": "token", "text": r.answer}; yield {"type": "done", **r.dict()}; return
                msgs = self._prepare_messages(cfg, question, history, hits, grounded)
                buf, full, decided, first_tok, strip = "", "", not grounded, None, CiteStripper()
                async for piece in self.llm.stream(msgs, max_tokens=cfg.max_response_tokens, temperature=0.0):
                    if first_tok is None:
                        first_tok = time.perf_counter()
                    full += piece
                    if decided:
                        out = strip.feed(piece)
                        if out:
                            yield {"type": "token", "text": out}
                        continue
                    buf += piece
                    if len(buf.strip()) >= len(NO_ANSWER):          # enough text to know whether it is a refusal
                        decided = True
                        if buf.strip().upper().startswith(NO_ANSWER):
                            break
                        out = strip.feed(buf)
                        if out:
                            yield {"type": "token", "text": out}
                if not decided and buf and not buf.strip().upper().startswith(NO_ANSWER):   # very short complete answer
                    out = strip.feed(buf)
                    if out:
                        yield {"type": "token", "text": out}
                tail = strip.flush() if decided and not full.strip().upper().startswith(NO_ANSWER) else ""
                if tail:
                    yield {"type": "token", "text": tail}
                t2 = time.perf_counter()
                res = self._finalize(cfg, full, hits, best, grounded,
                                     {"retrieve": round((t1 - t0) * 1000),
                                      "first_token": round(((first_tok or t2) - t1) * 1000),
                                      "total": round((t2 - t0) * 1000)})
                if res.fallback:
                    yield {"type": "replace", "text": res.answer}
                yield {"type": "done", **res.dict()}
            finally:
                self.in_flight -= 1
