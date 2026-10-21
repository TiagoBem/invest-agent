"""robots.txt per RFC 9309: group selection by product token, '*' and '$' patterns, longest match wins, Allow wins
ties. Availability rules (stricter than the RFC where it matters):
  2xx text  -> parse;   2xx that is an HTML page (outage/sorry page) -> UNAVAILABLE -> disallow all
  404 / 410 -> no restrictions (RFC 9309 s.2.3.1.3)
  401 / 403 -> disallow all (conservative; e.g. sec.gov answers 403 without a declared User-Agent)
  5xx / network error -> disallow all (RFC 9309 s.2.3.1.4)"""
import re
import time
from urllib.parse import urlsplit


def _pattern_to_regex(p):
    anchored = p.endswith("$")
    if anchored:
        p = p[:-1]
    rx = "".join(".*" if ch == "*" else re.escape(ch) for ch in p)
    return re.compile(rx + ("$" if anchored else ""))


class Rules:
    def __init__(self, rules=(), mode="parsed"):
        self.rules = [(allow, pat, _pattern_to_regex(pat)) for allow, pat in rules if pat]
        self.mode = mode                      # parsed | allow_all | disallow_all

    def allowed(self, path):
        if self.mode == "allow_all":
            return True
        if self.mode == "disallow_all":
            return False
        if path == "/robots.txt":
            return True
        best = None
        for allow, pat, rx in self.rules:
            if rx.match(path):
                key = (len(pat), allow)
                if best is None or key > best:
                    best = key
        return True if best is None else best[1]


def parse(text, agent="invest-agent"):
    groups, cur, last_was_ua = [], None, False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if not last_was_ua:
                cur = {"agents": [], "rules": []}; groups.append(cur)
            cur["agents"].append(v.lower()); last_was_ua = True
        elif k in ("allow", "disallow") and cur is not None:
            cur["rules"].append((k == "allow", v)); last_was_ua = False
        else:
            last_was_ua = False
    token = agent.lower()
    mine = [g for g in groups if any(a != "*" and a in token for a in g["agents"])]
    chosen = mine or [g for g in groups if "*" in g["agents"]]
    return Rules([r for g in chosen for r in g["rules"]])


class RobotsGate:
    def __init__(self, fetch, agent="invest-agent", ttl_s=86400, clock=time.time):
        self.fetch, self.agent, self.ttl, self.clock = fetch, agent, ttl_s, clock
        self._cache = {}
        self.log = []

    def rules_for(self, url):
        u = urlsplit(url)
        key = f"{u.scheme}://{u.netloc}"
        hit = self._cache.get(key)
        if hit and self.clock() - hit[0] < self.ttl:
            return hit[1]
        try:
            r = self.fetch(key + "/robots.txt")
            status, ctype, body = r.status, r.headers.get("content-type", ""), r.body or b""
            text = body.decode("utf-8", "replace")
            if 200 <= status < 300:
                looks_html = "html" in ctype.lower() or text.lstrip()[:1] == "<"
                rules = Rules(mode="disallow_all") if looks_html else parse(text, self.agent)
                why = "html_instead_of_robots" if looks_html else "parsed"
            elif status in (404, 410):
                rules, why = Rules(mode="allow_all"), f"http_{status}"
            else:
                rules, why = Rules(mode="disallow_all"), f"http_{status}"
        except Exception as e:  # network / retries exhausted -> fail closed
            rules, why = Rules(mode="disallow_all"), f"unreachable:{type(e).__name__}"
        self.log.append({"host": key, "result": why, "mode": rules.mode})
        self._cache[key] = (self.clock(), rules)
        return rules

    def check(self, url):
        u = urlsplit(url)
        path = (u.path or "/") + (("?" + u.query) if u.query else "")
        rules = self.rules_for(url)
        return rules.allowed(path), rules.mode
