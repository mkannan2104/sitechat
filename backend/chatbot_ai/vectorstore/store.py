"""Qdrant access. Tenant isolation is enforced HERE: no read or delete path exists without tenant_id+chatbot_id,
and the filter is added unconditionally inside the store - callers cannot forget it."""
from __future__ import annotations
import logging, uuid
from dataclasses import dataclass
from qdrant_client import QdrantClient, models as qm
from ..config import settings

log = logging.getLogger("chatbot_ai.vectorstore")
NS = uuid.UUID("6f1c7a0e-5b0a-4d2e-9a43-1c2f6f1d9a10")


@dataclass
class Hit:
    score: float
    text: str
    url: str
    title: str
    heading: str
    page_id: str
    chunk_idx: int
    id: str = ""


def _check(tenant_id: str, chatbot_id: str):
    for name, v in (("tenant_id", tenant_id), ("chatbot_id", chatbot_id)):
        if not v or not isinstance(v, str) or not v.strip():
            raise ValueError(f"{name} is required for every vector operation")


def _flt(tenant_id: str, chatbot_id: str, extra: list | None = None) -> qm.Filter:
    _check(tenant_id, chatbot_id)
    must = [qm.FieldCondition(key="tenant_id", match=qm.MatchValue(value=tenant_id)),
            qm.FieldCondition(key="chatbot_id", match=qm.MatchValue(value=chatbot_id))]
    return qm.Filter(must=must + (extra or []))


class VectorStore:
    def __init__(self, collection: str | None = None, client: QdrantClient | None = None):
        self.collection = collection or settings.qdrant_collection
        if client:
            self.client = client
        elif settings.qdrant_path:
            self.client = QdrantClient(path=settings.qdrant_path)
        else:
            self.client = QdrantClient(url=settings.qdrant_url, timeout=30)

    def ensure(self) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(self.collection, vectors_config=qm.VectorParams(
                size=settings.embed_dim, distance=qm.Distance.COSINE))
        for field in ("tenant_id", "chatbot_id"):
            try:
                self.client.create_payload_index(self.collection, field, qm.PayloadSchemaType.KEYWORD)
            except Exception:
                pass   # already exists / unsupported in local mode

    def delete_chatbot(self, tenant_id: str, chatbot_id: str) -> None:
        if self.client.collection_exists(self.collection):
            self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=_flt(tenant_id, chatbot_id)))

    def upsert(self, tenant_id: str, chatbot_id: str, items: list[dict], vectors: list[list[float]], batch: int = 128) -> int:
        _check(tenant_id, chatbot_id)
        self.ensure()
        pts = []
        for it, v in zip(items, vectors):
            pid = str(uuid.uuid5(NS, f"{tenant_id}|{chatbot_id}|{it['page_id']}|{it['chunk_idx']}"))
            pts.append(qm.PointStruct(id=pid, vector=v, payload={**it, "tenant_id": tenant_id, "chatbot_id": chatbot_id}))
        for i in range(0, len(pts), batch):
            self.client.upsert(self.collection, points=pts[i:i + batch], wait=True)
        return len(pts)

    def delete_pages(self, tenant_id: str, chatbot_id: str, page_ids: list[str]) -> None:
        """Remove every chunk of the given pages (still scoped to tenant+chatbot)."""
        if page_ids and self.client.collection_exists(self.collection):
            self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=_flt(
                tenant_id, chatbot_id, [qm.FieldCondition(key="page_id", match=qm.MatchAny(any=list(page_ids)))])))

    def search(self, tenant_id: str, chatbot_id: str, vector: list[float], limit: int = 8) -> list[Hit]:
        _check(tenant_id, chatbot_id)
        if not self.client.collection_exists(self.collection):
            return []
        res = self.client.query_points(self.collection, query=vector, query_filter=_flt(tenant_id, chatbot_id),
                                       limit=limit, with_payload=True).points
        out = []
        for r in res:
            p = r.payload or {}
            # defence in depth: never return a point that is not ours even if the filter were bypassed
            if p.get("tenant_id") != tenant_id or p.get("chatbot_id") != chatbot_id:
                log.error("ISOLATION VIOLATION filtered out point %s", r.id)
                continue
            out.append(Hit(score=r.score, text=p.get("text", ""), url=p.get("url", ""), title=p.get("title", ""),
                           heading=p.get("heading", ""), page_id=p.get("page_id", ""),
                           chunk_idx=p.get("chunk_idx", 0), id=str(r.id)))
        return out

    def count(self, tenant_id: str, chatbot_id: str) -> int:
        _check(tenant_id, chatbot_id)
        if not self.client.collection_exists(self.collection):
            return 0
        return self.client.count(self.collection, count_filter=_flt(tenant_id, chatbot_id), exact=True).count

    def total_points(self) -> int:
        return self.client.count(self.collection, exact=True).count if self.client.collection_exists(self.collection) else 0
