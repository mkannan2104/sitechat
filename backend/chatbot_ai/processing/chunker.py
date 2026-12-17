"""Structure-aware chunking. Every chunk carries page title + heading path so it is self-explanatory."""
from __future__ import annotations
import re
from dataclasses import dataclass
from ..config import settings


@dataclass
class Chunk:
    text: str            # what gets embedded and shown to the LLM
    heading: str
    idx: int


def _wc(s: str) -> int:
    return len(s.split())


def chunk_page(title: str, text: str, max_words: int | None = None, overlap: int | None = None) -> list[Chunk]:
    max_words = max_words or int(settings.chunk_tokens * 0.75)
    overlap = settings.chunk_overlap // 2 if overlap is None else overlap
    # split into (heading_path, block) units
    blocks: list[tuple[str, str]] = []
    path: dict[int, str] = {}
    for part in re.split(r"\n{2,}|\n(?=#)", text):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(#{1,6}) (.+)", part)
        if m:
            lvl = len(m.group(1))
            path = {k: v for k, v in path.items() if k < lvl}
            path[lvl] = m.group(2)
            rest = part[m.end():].strip()
            if rest:
                blocks.append((" > ".join(path[k] for k in sorted(path)), rest))
            continue
        blocks.append((" > ".join(path[k] for k in sorted(path)), part))

    chunks: list[Chunk] = []
    cur: list[str] = []
    cur_head = ""

    def flush():
        nonlocal cur
        if cur:
            body = "\n".join(cur).strip()
            head = f"{title} | {cur_head}" if cur_head and cur_head != title else title
            chunks.append(Chunk(text=f"{head}\n{body}", heading=cur_head, idx=len(chunks)))
            tail = " ".join(body.split()[-overlap:]) if overlap else ""
            cur = [tail] if tail and _wc(body) > max_words else []

    for head, block in blocks:
        if cur and (head != cur_head and _wc(" ".join(cur)) > max_words // 3 or _wc(" ".join(cur)) + _wc(block) > max_words):
            flush()
        cur_head = head or cur_head
        if _wc(block) > max_words:                       # oversized block: split on sentences
            sents, buf = re.split(r"(?<=[.!?])\s+", block), []
            for s in sents:
                if buf and _wc(" ".join(buf)) + _wc(s) > max_words:
                    cur.append(" ".join(buf)); flush(); buf = []
                buf.append(s)
            if buf:
                cur.append(" ".join(buf))
        else:
            cur.append(block)
    flush()
    return [c for c in chunks if _wc(c.text) >= 4]
