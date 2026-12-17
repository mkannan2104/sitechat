from __future__ import annotations
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import httpx


class Robots:
    """robots.txt rules, crawl-delay and sitemap references for one host."""

    def __init__(self, user_agent: str):
        self.ua = user_agent
        self.rp = RobotFileParser()
        self.sitemaps: list[str] = []
        self._delays: dict[str, float] = {}

    async def load(self, client: httpx.AsyncClient, base_url: str) -> None:
        p = urlparse(base_url)
        try:
            r = await client.get(f"{p.scheme}://{p.netloc}/robots.txt")
        except httpx.HTTPError:
            self.rp.allow_all = True
            return
        ctype = r.headers.get("content-type", "").lower()
        if r.status_code in (401, 403):
            self.rp.disallow_all = True            # RFC 9309: unauthorized => assume complete disallow
        elif r.status_code == 200 and "html" not in ctype:
            self.rp.parse(r.text.splitlines())
            self._delays = self._parse_delays(r.text)
            self.sitemaps = [l.split(":", 1)[1].strip() for l in r.text.splitlines()
                             if l.lower().startswith("sitemap:")]
        else:                                      # 404, 5xx, SPA fallback html => no rules
            self.rp.allow_all = True

    def allowed(self, url: str) -> bool:
        return self.rp.can_fetch(self.ua, url)

    @staticmethod
    def _parse_delays(text: str) -> dict[str, float]:
        """urllib's parser only accepts integer Crawl-delay and silently drops '0.5', so read it ourselves."""
        delays: dict[str, float] = {}
        agents: list[str] = []
        in_rules = False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, _, val = line.partition(":")
            key, val = key.strip().lower(), val.strip()
            if key == "user-agent":
                if in_rules:
                    agents, in_rules = [], False
                agents.append(val.lower())
            else:
                in_rules = True
                if key == "crawl-delay":
                    try:
                        d = float(val)
                    except ValueError:
                        continue
                    for a in agents:
                        delays[a] = d
        return delays

    def crawl_delay(self) -> float | None:
        token = self.ua.split("/")[0].lower()
        for name, d in self._delays.items():
            if name != "*" and name in token:
                return d
        return self._delays.get("*")
