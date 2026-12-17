"""Per-page structured processing with the LLM. Original text is ALWAYS preserved next to the AI fields."""
from __future__ import annotations
import asyncio, json, logging, re
from datetime import datetime, timezone
from ..config import settings
from ..inference.client import LLMClient

log = logging.getLogger("chatbot_ai.processing")
CATEGORIES = ["home", "about", "products", "services", "pricing", "contact", "blog", "faq", "docs", "legal", "careers", "other"]
MAX_INPUT_CHARS = 7000

SYSTEM = ("You analyse one web page and return structured JSON. Use ONLY facts stated in the page text. "
          "Never add outside knowledge. If something is not in the text, leave it out. Output JSON only, no prose.")
PROMPT = """Page title: {title}
Page URL: {url}

PAGE TEXT:
\"\"\"
{text}
\"\"\"

Return a JSON object with exactly these keys:
{{"description": "one sentence describing the page",
 "summary": "2-3 sentence summary using only the text",
 "category": one of {cats},
 "important_facts": ["short factual statements copied or closely paraphrased from the text, max 8"],
 "products_and_services": [{{"name": "...", "description": "...", "price": "as written, or null"}}],
 "qa": [{{"question": "...", "answer": "answer fully supported by the text"}}]}}
Use empty lists when nothing applies. At most 5 qa items. JSON only."""


def parse_json(raw: str) -> dict | None:
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    s, e = raw.find("{"), raw.rfind("}")
    if s < 0 or e <= s:
        return None
    try:
        obj = json.loads(raw[s:e + 1])
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def _extractive(text: str) -> str:
    body = re.sub(r"^#+ .*$", "", text, flags=re.M)
    sents = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", body).strip())
    return " ".join(sents[:2])[:400]


def _clean(obj: dict, page: dict) -> dict:
    def strs(v, n):
        return [str(x).strip() for x in v if str(x).strip()][:n] if isinstance(v, list) else []
    cat = str(obj.get("category", "other")).lower().strip()
    prods = []
    for p in obj.get("products_and_services", []) if isinstance(obj.get("products_and_services"), list) else []:
        if isinstance(p, dict) and p.get("name"):
            prods.append({"name": str(p["name"]), "description": str(p.get("description") or ""),
                          "price": (str(p["price"]) if p.get("price") not in (None, "", "null") else None)})
    qa = []
    for q in obj.get("qa", []) if isinstance(obj.get("qa"), list) else []:
        if isinstance(q, dict) and q.get("question") and q.get("answer"):
            qa.append({"question": str(q["question"]), "answer": str(q["answer"])})
    return {"description": str(obj.get("description") or page.get("description") or "").strip(),
            "summary": str(obj.get("summary") or "").strip() or _extractive(page["text"]),
            "category": cat if cat in CATEGORIES else "other",
            "important_facts": strs(obj.get("important_facts"), 8),
            "products_and_services": prods[:12], "qa": qa[:5]}


async def process_page(page: dict, llm: LLMClient) -> dict:
    text = page["text"]
    prompt = PROMPT.format(title=page.get("title", ""), url=page["url"], text=text[:MAX_INPUT_CHARS],
                           cats=json.dumps(CATEGORIES))
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    obj, method = None, "llm"
    for attempt in range(2):
        try:
            raw = await llm.chat(msgs, max_tokens=900, temperature=0.0 if attempt == 0 else 0.3)
        except Exception as e:
            log.warning("llm failed on %s: %s", page["url"], e)
            break
        obj = parse_json(raw)
        if obj:
            break
    if obj is None:
        obj, method = {}, "extractive_fallback"
    out = _clean(obj, page)
    return {
        "page_id": page["page_id"], "source_url": page["url"], "title": page.get("title", ""),
        **out,
        "original_text": text,                      # never depend on summaries alone
        "headings": page.get("headings", []), "lang": page.get("lang"),
        "processing": {"method": method, "model": settings.llm_model_name,
                       "processed_at": datetime.now(timezone.utc).isoformat()},
    }


async def process_tenant(tenant: str, llm: LLMClient | None = None, concurrency: int = 2, progress=None) -> dict:
    d = settings.tenant_dir(tenant)
    src, dst = d / "raw" / "pages", d / "processed"
    if not src.exists():
        raise FileNotFoundError(f"no crawl data for tenant {tenant!r}; run `chatbot-ai crawl <url> --tenant {tenant}` first")
    dst.mkdir(parents=True, exist_ok=True)
    for old in dst.glob("*.json"):
        old.unlink()
    llm = llm or LLMClient()
    pages = [json.loads(p.read_text()) for p in sorted(src.glob("*.json"))]
    pages = [p for p in pages if len(p.get("text", "")) >= 20]
    sem, stats = asyncio.Semaphore(concurrency), {"pages": len(pages), "llm": 0, "extractive_fallback": 0}

    async def one(p):
        async with sem:
            res = await process_page(p, llm)
        (dst / f"{p['page_id']}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        stats[res["processing"]["method"]] += 1
        if progress:
            progress(stats["llm"] + stats["extractive_fallback"], len(pages), p["url"])
    await asyncio.gather(*[one(p) for p in pages])
    return stats
