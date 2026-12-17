from __future__ import annotations
import json, time
from ..config import settings
from ..embedding.embedder import embedder
from ..processing.chunker import chunk_page
from .store import VectorStore


def index_tenant(tenant: str, chatbot_id: str = "default", store: VectorStore | None = None, from_raw: bool = False) -> dict:
    """(Re)build the index for one tenant+chatbot. Replaces previous vectors for that pair.
    Source is the processed pages (default) or, with from_raw=True, the crawled pages directly - both carry the same
    ORIGINAL text, which is the only thing that is ever indexed."""
    sub = "raw/pages" if from_raw else "processed"
    d = settings.tenant_dir(tenant) / sub
    files = sorted(d.glob("*.json")) if d.exists() else []
    if not files:
        raise FileNotFoundError(f"no {'crawled' if from_raw else 'processed'} pages for tenant {tenant!r}; "
                                f"run `chatbot-ai {'crawl' if from_raw else 'process'} ... --tenant {tenant}`")
    store = store or VectorStore()
    t0, items = time.time(), []
    for f in files:
        p = json.loads(f.read_text())
        if from_raw:                                     # normalise the crawl record to the processed-page shape
            if len(p.get("text", "")) < 20:
                continue
            p = {"page_id": p["page_id"], "source_url": p["url"], "title": p.get("title", ""), "original_text": p["text"]}
        # Only ORIGINAL page text is indexed: LLM summaries/Q&A are never retrievable evidence (they could contain errors)
        for c in chunk_page(p["title"] or p["source_url"], p["original_text"]):
            items.append({"page_id": p["page_id"], "chunk_idx": c.idx, "text": c.text, "url": p["source_url"],
                          "title": p["title"], "heading": c.heading, "kind": "content", "category": p.get("category", "")})
    vecs = embedder.embed_documents([i["text"] for i in items])
    store.ensure()
    store.delete_chatbot(tenant, chatbot_id)
    n = store.upsert(tenant, chatbot_id, items, vecs)
    return {"tenant": tenant, "chatbot": chatbot_id, "pages": len(files), "chunks": n, "seconds": round(time.time() - t0, 2)}
