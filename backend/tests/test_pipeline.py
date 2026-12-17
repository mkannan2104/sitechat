"""Content processing / summarisation, chunking, embeddings, vector search and tenant isolation."""
import asyncio, json
import numpy as np
import pytest
from chatbot_ai.config import settings
from chatbot_ai.embedding.embedder import embedder
from chatbot_ai.processing.chunker import chunk_page
from chatbot_ai.processing.processor import CATEGORIES, process_page, parse_json
from chatbot_ai.vectorstore.store import VectorStore


def processed(tenant):
    return [json.loads(f.read_text()) for f in (settings.tenant_dir(tenant) / "processed").glob("*.json")]


def raw(tenant):
    return {json.loads(f.read_text())["page_id"]: json.loads(f.read_text()) for f in (settings.tenant_dir(tenant) / "raw/pages").glob("*.json")}


# ------------------------------------------------------------------ summarisation / structured processing
def test_every_page_processed_with_original_text_preserved(kb):
    pages, rawp = processed(kb["solar"]), raw(kb["solar"])
    assert len(pages) >= 12
    for p in pages:
        assert p["original_text"] == rawp[p["page_id"]]["text"]          # originals never replaced by summaries
        assert p["source_url"].startswith("http") and p["summary"].strip()
        assert p["category"] in CATEGORIES
        assert isinstance(p["important_facts"], list) and isinstance(p["products_and_services"], list) and isinstance(p["qa"], list)
        assert p["processing"]["method"] in ("llm", "extractive_fallback")


def test_summary_is_faithful_for_a_known_page(kb):
    p = next(p for p in processed(kb["solar"]) if p["source_url"].endswith("panel-x400.html"))
    blob = (p["summary"] + " " + p["description"] + " " + " ".join(p["important_facts"])).lower()
    assert "x400" in blob and ("400" in blob)
    assert p["processing"]["method"] == "llm"
    for invented in ("$999", "50-year", "1000 w"):
        assert invented not in blob


def test_llm_failure_falls_back_to_extractive_summary():
    class Garbage:
        async def chat(self, *a, **k):
            return "I cannot produce json, sorry"
    page = {"page_id": "x", "url": "http://x/", "title": "T", "text": "# Hello\nWe sell widgets in Ohio. We are open daily. Extra text."}
    r = asyncio.run(process_page(page, Garbage()))
    assert r["processing"]["method"] == "extractive_fallback" and "widgets" in r["summary"] and r["original_text"] == page["text"]


def test_json_parser_tolerates_fences_and_prose():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Sure! Here you go: {"a": {"b": 2}} done') == {"a": {"b": 2}}
    assert parse_json("no json here") is None


# ------------------------------------------------------------------ chunking
def test_chunking_keeps_headings_tables_and_splits_long_text():
    text = "# Specs\nPlan | Seats\nBasic | 3\n\n# Story\n" + " ".join(f"Sentence number {i} about the history of the firm." for i in range(120))
    chunks = chunk_page("Doc", text, max_words=60, overlap=8)
    assert len(chunks) > 3
    assert all(c.text.startswith("Doc") for c in chunks)                  # every chunk is self-describing
    assert any("Basic | 3" in c.text and c.heading == "Specs" for c in chunks)
    assert max(len(c.text.split()) for c in chunks) < 60 * 1.6


# ------------------------------------------------------------------ embeddings
def test_embedding_shape_norm_batch_consistency():
    texts = ["Solar panels cost $240.", "The clinic opens at 8 AM.", "Quarterly revenue grew."]
    batch = np.array(embedder.embed_documents(texts))
    single = np.array([embedder.embed_documents([t])[0] for t in texts])
    assert batch.shape == (3, settings.embed_dim)
    assert np.allclose(np.linalg.norm(batch, axis=1), 1, atol=1e-3)
    assert np.allclose(batch, single, atol=1e-3)


def test_embedding_semantics():
    q = np.array(embedder.embed_query("how much does a solar panel cost?"))
    docs = np.array(embedder.embed_documents(["The Panel X400 costs $240 per panel.", "Our dentists are open Tuesday to Saturday.", "The quokka lives on Rottnest Island."]))
    sims = docs @ q
    assert sims.argmax() == 0 and sims[0] - sims[1:].max() > 0.15


def test_embedding_throughput_batch_is_faster_than_loop():
    import time
    texts = [f"Brightwave installs solar system number {i} with a long warranty." * 3 for i in range(96)]
    embedder.embed_documents(texts[:4])
    t = time.perf_counter(); embedder.embed_documents(texts, batch_size=48); batched = time.perf_counter() - t
    t = time.perf_counter(); [embedder.embed_documents([x], batch_size=1) for x in texts]; looped = time.perf_counter() - t
    assert batched < looped


# ------------------------------------------------------------------ vector search
@pytest.mark.parametrize("q,expected", [
    ("How much does the Panel X400 cost?", "panel-x400.html"),
    ("Who is the head of engineering?", "about/team.html"),
    ("is there a spring promotion with a free upgrade", "hidden-offer.html"),
    ("how does cold weather affect production in winter", "blog/post-2.html"),
])
def test_vector_search_returns_expected_page_first(kb, q, expected):
    hits = VectorStore().search(kb["solar"], "default", embedder.embed_query(q), limit=3)
    assert hits and hits[0].url.endswith(expected), [h.url for h in hits]
    assert hits[0].text and hits[0].title and hits[0].score > 0.45


def test_confidence_gate_never_rejects_real_questions_and_catches_unrelated_ones(kb):
    """Cosine scores of on-topic vs off-topic questions OVERLAP (measured: on-topic min ~0.49, off-topic max ~0.56 for
    on-domain-but-unanswerable questions like 'refund policy'). So the gate is only a cheap pre-filter: it must never
    reject a legitimate question, and must catch clearly unrelated ones. Unsupported on-topic questions are the LLM's job
    (see test_rag.py)."""
    s = VectorStore()
    best = lambda q: s.search(kb["solar"], "default", embedder.embed_query(q), 1)[0].score
    on = ["How much does the Panel X400 cost?", "Who is the CEO?", "What warranty does the battery have?", "What are your opening hours?",
          "Is there a spring promotion?", "tell me about winter production"]
    off = ["What is the capital of France?", "Write python code to sort a list", "Solve 12 * 13"]
    assert min(best(q) for q in on) >= settings.min_score                   # no false rejections
    mean = lambda xs: sum(xs) / len(xs)
    assert mean([best(q) for q in off]) < mean([best(q) for q in on]) - 0.1  # signal exists, but individual junk queries can still
    # score 0.45-0.5 (measured), so they pass this gate BY DESIGN and are refused by the LLM instead (test_rag.py).


# ------------------------------------------------------------------ tenant isolation (store level)
def test_search_is_scoped_to_tenant_and_chatbot(kb):
    s = VectorStore()
    q = embedder.embed_query("teeth whitening price")
    solar = s.search(kb["solar"], "default", q, 50)
    dental = s.search(kb["dental"], "default", q, 50)
    assert solar and dental
    assert all(":5200" in h.url for h in solar) and all(":5204" in h.url for h in dental)    # no cross-contamination
    assert any("$350" in h.text for h in dental) and not any("$350" in h.text for h in solar)
    assert s.search(kb["solar"], "other-chatbot", q, 50) == []                                 # chatbot id isolates too
    assert s.search("pytest-nonexistent", "default", q, 50) == []
    assert s.count(kb["solar"], "default") > 0 and s.count("pytest-nonexistent", "default") == 0


@pytest.mark.parametrize("t,c", [("", "default"), ("a", ""), ("  ", "x")])
def test_store_refuses_unscoped_operations(t, c):
    s = VectorStore()
    with pytest.raises(ValueError):
        s.search(t, c, [0.0] * settings.embed_dim)
    with pytest.raises(ValueError):
        s.count(t, c)
    with pytest.raises(ValueError):
        s.delete_chatbot(t, c)


def test_reindexing_one_tenant_does_not_touch_another(kb):
    from chatbot_ai.vectorstore.indexer import index_tenant
    s = VectorStore()
    before = s.count(kb["dental"], "default")
    index_tenant(kb["solar"], "default")                                    # rebuild solar
    assert s.count(kb["dental"], "default") == before
    s.delete_chatbot(kb["solar"], "tmp-bot")                                # deleting an empty/other chatbot is harmless
    assert s.count(kb["solar"], "default") > 0
