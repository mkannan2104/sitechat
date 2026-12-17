from __future__ import annotations
import re, time
from collections import OrderedDict
from threading import Lock


class TTLCache:
    """Small LRU+TTL cache for repeated first-turn questions. Keys include tenant, chatbot, config + index version."""
    def __init__(self, size: int = 256, ttl: float = 3600):
        self.size, self.ttl, self.d, self.lock = size, ttl, OrderedDict(), Lock()
        self.hits = self.misses = 0

    @staticmethod
    def norm(q: str) -> str:
        return re.sub(r"[^\w\s]", "", q.lower()).strip()

    def get(self, key):
        with self.lock:
            v = self.d.get(key)
            if v and time.time() - v[0] < self.ttl:
                self.d.move_to_end(key); self.hits += 1
                return v[1]
            self.d.pop(key, None); self.misses += 1
            return None

    def put(self, key, val):
        with self.lock:
            self.d[key] = (time.time(), val)
            self.d.move_to_end(key)
            while len(self.d) > self.size:
                self.d.popitem(last=False)

    def stats(self):
        return {"size": len(self.d), "hits": self.hits, "misses": self.misses}
