"""BGE embeddings (sentence-transformers on Apple GPU via MPS) and optional cross-encoder reranker.
Models load lazily and the reranker only when enabled, to keep memory low."""
from __future__ import annotations
import logging, threading
from ..config import settings
from ..models import manager

log = logging.getLogger("chatbot_ai.embedding")
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "   # BGE v1.5 retrieval instruction


def _device() -> str:
    import torch
    return "mps" if torch.backends.mps.is_available() else "cpu"


class Embedder:
    def __init__(self):
        self._model = None
        self._lock = threading.Lock()

    @property
    def model(self):
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer
                if not manager.is_downloaded(settings.embed_repo):
                    raise RuntimeError("embedding model missing: run `chatbot-ai models download`")
                self._model = SentenceTransformer(str(manager.local_path(settings.embed_repo)), device=_device())
                log.info("embedding model loaded on %s", _device())
            return self._model

    def embed_documents(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        if not texts:
            return []
        with self._lock_run():
            v = self.model.encode(texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False)
        return v.tolist()

    def embed_query(self, q: str) -> list[float]:
        with self._lock_run():
            return self.model.encode([QUERY_PREFIX + q], normalize_embeddings=True, show_progress_bar=False)[0].tolist()

    _run_lock = threading.Lock()
    def _lock_run(self):            # serialize GPU encode calls across threads
        return Embedder._run_lock

    def unload(self):
        self._model = None


class Reranker:
    def __init__(self):
        self._model = None

    def _load(self):
        if self._model is None:
            from sentence_transformers import CrossEncoder
            if not manager.is_downloaded(settings.rerank_repo):
                raise RuntimeError("reranker missing: run `chatbot-ai models download --role reranker`")
            self._model = CrossEncoder(str(manager.local_path(settings.rerank_repo)), device=_device())
        return self._model

    def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        with Embedder._run_lock:
            return [float(s) for s in self._load().predict([(query, p) for p in passages], show_progress_bar=False)]


embedder = Embedder()
reranker = Reranker()
