"""SEC EDGAR 8-K Item 2.02 ("Results of Operations and Financial Condition") earnings releases.

Flow per CIK: data.sec.gov submissions JSON -> 8-K / 8-K/A with item 2.02 -> filing index page (-index.htm) ->
EX-99.1 press release (fallback EX-99 / EX-99.01). Stored: filing metadata, exact acceptance timestamp, exhibit URL +
hash + length, headline, fiscal-period mention, and guidance/outlook sentences (SEC content is public information).

TIMESTAMP NOTE (verified 2026-10-21 on AAPL 0000320193-26-000018): the index page shows
"Accepted 2026-07-30 16:30:28" and the SGML header ACCEPTANCE-DATETIME 20260730163028 - EDGAR local time
(America/New_York) - i.e. 20:30:28 UTC. The submissions JSON reports "2026-07-31T00:30:28.000Z", which is NOT the
UTC instant (it is off by the New York UTC offset). This adapter uses the index-page value + zoneinfo and keeps the
JSON string for audit (`submissions_acceptance_raw`, `submissions_json_offset_h`)."""
import datetime as dt
import json
import re
import statistics
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

from .base import Collector, ValidationFailed
from .fingerprint import html_fp, json_fp
from .news_tags import tag_filing

NY = ZoneInfo("America/New_York")
INDEX_SELECTORS = {
    "accepted": r'Accepted</div>\s*<div class="info">\s*\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}',
    "period": r'Period of Report</div>\s*<div class="info">',
    "file_table": r'<table class="tableFile"',
    "type_header": r'<th[^>]*>\s*Type\s*</th>',
}
GUIDANCE_RX = re.compile(
    r"\b(outlook|guidance|expects?|expected|anticipates?|forecasts?|projects?|targets?|reaffirm\w*|raises?|lowers?)\b"
    r"[^.]{0,300}?(\$\s?\d|\d+(\.\d+)?\s?(%|percent|billion|million)|range)", re.I)
PERIOD_RX = re.compile(r"\b(first|second|third|fourth|1st|2nd|3rd|4th)[- ](fiscal[- ])?quarter(\s+(of\s+)?(fiscal\s+(year\s+)?)?(\d{4}))?"
                       r"|\b(fiscal\s+(year\s+)?\d{4})\b|\bQ([1-4])\s*(FY)?\s*'?(\d{2,4})\b", re.I)
QN = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4}


class _Text(HTMLParser):
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table", "td"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, a):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, d):
        if not self.skip:
            self.parts.append(d)


HEADER_LINE = re.compile(r"^(EX-\d+(\.\d+)?|\d+|[\w.-]+\.html?|exhibit\s+99(\.\d+)?)$", re.I)


def html_text(html):
    p = _Text(); p.feed(html)
    lines = [re.sub(r"[ \t\u00a0]+", " ", l).strip() for l in "".join(p.parts).splitlines()]
    lines = [l for l in lines if l]
    while lines and HEADER_LINE.match(lines[0]):        # EDGAR document header remnants (type, seq, filename)
        lines.pop(0)
    return "\n".join(lines)


def parse_index(html):
    m = re.search(r'Accepted</div>\s*<div class="info">\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})', html)
    per = re.search(r'Period of Report</div>\s*<div class="info">\s*(\d{4}-\d{2}-\d{2})', html)
    docs = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S | re.I):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)
        href = re.search(r'href="([^"]+)"', row)
        if len(cells) >= 4 and href:
            docs.append({"description": re.sub(r"<[^>]+>|&nbsp;", " ", cells[1]).strip(),
                         "href": href.group(1), "type": re.sub(r"<[^>]+>|&nbsp;", "", cells[3]).strip()})
    return (m.group(1) if m else None), (per.group(1) if per else None), docs


def accepted_to_utc(s):
    d = dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY)
    return d.astimezone(dt.timezone.utc).isoformat()


def fiscal_period(text):
    m = PERIOD_RX.search(text[:4000])
    if not m:
        return None
    if m.group(1):
        q = QN[m.group(1).lower()]
        return f"Q{q} FY{m.group(7)}" if m.group(7) else f"Q{q}"
    if m.group(8):
        return re.sub(r"\s+", " ", m.group(8)).upper().replace("FISCAL YEAR", "FY").replace("FISCAL", "FY").replace(" ", "")
    yr = m.group(12)
    return f"Q{m.group(10)} FY{('20' + yr) if len(yr) == 2 else yr}"


FACT_RX = re.compile(r"\b(revenues?|net sales|net income|net loss|operating income|diluted (earnings|net income|loss)|"
                     r"per diluted share|diluted EPS|EPS)\b", re.I)
MONEY_RX = re.compile(r"\$\s?\(?\d[\d,]*(\.\d+)?\)?(\s?(billion|million|thousand))?", re.I)
REV_RX = re.compile(r"\b(?:total |consolidated |operating )?(?:revenues?|net sales)\b[^$]{0,60}?(?:was|were|of|totaled|to|reached)\s+"
                    r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?(billion|million)", re.I)
EPS_RX = re.compile(r"(?:\$\s?(\(?\d+\.\d{2}\)?)\s+per diluted share)|(?:diluted (?:earnings|net income|EPS|loss)[^$]{0,50}?"
                    r"(?:of|was|were|to)\s+\$\s?(\(?\d+\.\d{2}\)?))|"
                    # v3: "net loss per share was $(0.02)" (a loss per share is the same basic and diluted)
                    r"(?:net loss per (?:basic and diluted |diluted )?share[^$]{0,20}?(?:of|was|were)\s+\$\s?(\(?\d+\.\d{2}\)?))",
                    re.I)
# v3: summary-table label with the unit in the label, e.g. "Total revenues (in millions)" then "$" then "50,647".
TABLE_REV_RX = re.compile(r"^(total revenues?|total net revenues?|total net sales)\s*\((?:\$\s*)?in (millions|billions)\)\s*$",
                          re.I)


def _sentences(text):
    out = []
    for line in text.splitlines():                      # html_text breaks on block tags, so a line is a paragraph or bullet
        out.extend(x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z(\u2022])|\s*[\u2022\u25e6\u25aa\u00b7]\s*", line)
                   if x.strip())
    return out


def fact_sentences(text, limit=10):
    """Sentences that carry a reported money figure next to revenue / income / EPS wording (EX-99.1 is SEC public text)."""
    out = []
    for s in _sentences(text):
        if 20 < len(s) < 700 and FACT_RX.search(s) and MONEY_RX.search(s) and \
                not re.search(r"forward-looking statements|safe harbor|reconciliation", s, re.I):
            out.append(s[:400])
            if len(out) >= limit:
                break
    return out


def _num(v):
    neg = v.startswith("(") and v.endswith(")")
    x = float(v.strip("()").replace(",", ""))
    return -x if neg else x


def _rev_fact(s, i):
    m = REV_RX.search(s)
    if not m:
        return None
    mult = 1e9 if m.group(2).lower() == "billion" else 1e6
    sub = re.search(r"(subscription|segment|premium|service|recurring|brand|product)\s+(and \w+\s+)?(revenue|net sales)",
                    s[max(0, m.start() - 30):m.end()], re.I)
    return {"metric": "revenue", "value_usd": round(_num(m.group(1)) * mult, 2), "sentence_idx": i,
            "match": m.group(0)[:160], "scope": "sub_line" if sub else "headline"}


def _eps_fact(s, i):
    m = EPS_RX.search(s)
    if not m:
        return None
    return {"metric": "diluted_eps", "value_usd": _num(m.group(1) or m.group(2) or m.group(3)), "sentence_idx": i,
            "match": m.group(0)[:160], "adjusted": bool(re.search(r"adjusted|non-gaap", s[:max(0, m.start()) + 40], re.I))}


def numeric_facts(sentences):
    """Best-effort regex parse of revenue and diluted EPS figures. Each value carries its source sentence index;
    the sentence itself is the citation (values are not inferred beyond what the text states).
    v3: a headline (total) revenue beats an earlier sub-line figure; a GAAP EPS beats an earlier adjusted one."""
    rev = eps = None
    for i, s in enumerate(sentences):
        if rev is None or rev["scope"] == "sub_line":
            f = _rev_fact(s, i)
            if f and (rev is None or f["scope"] == "headline"):
                rev = f
        if eps is None or eps["adjusted"]:
            f = _eps_fact(s, i)
            if f and (eps is None or not f["adjusted"]):
                eps = f
    out = []
    for f in sorted((x for x in (rev, eps) if x), key=lambda x: x["sentence_idx"]):
        out.append(f)
    return out


def table_revenue(text):
    """v3: total revenue from a summary-table label that states its unit, e.g. Centene's
    "Total revenues (in millions)" / "$" / "50,647". -> (quoted cell text, fact) or None. First hit only."""
    lines = text.splitlines()
    for j, line in enumerate(lines):
        m = TABLE_REV_RX.match(line.strip())
        if not m:
            continue
        for k in range(j + 1, min(j + 4, len(lines))):
            v = lines[k].strip()
            if v in ("$", "US$"):
                continue
            if re.fullmatch(r"\(?\d[\d,]*(\.\d+)?\)?", v):
                mult = 1e9 if m.group(2).lower() == "billions" else 1e6
                quote = f"{line.strip()} $ {v}"
                return quote, {"metric": "revenue", "value_usd": round(_num(v) * mult, 2), "match": quote[:160],
                               "scope": "headline", "source": "summary_table"}
            break
    return None


def merge_table_revenue(fs, facts, text):
    """Add or replace the revenue fact with a summary-table total when the sentences gave none or only a sub-line.
    The flattened table cells are appended to fact_sentences so the value keeps a quoted citation."""
    cur = next((f for f in facts if f["metric"] == "revenue"), None)
    if cur is not None and cur.get("scope") != "sub_line":
        return fs, facts
    hit = table_revenue(text)
    if not hit:
        return fs, facts
    quote, f = hit
    fs = list(fs) + [quote]
    f["sentence_idx"] = len(fs) - 1
    facts = [x for x in facts if x["metric"] != "revenue"] + [f]
    return fs, facts


def guidance_sentences(text, limit=15):
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text.replace("\n", " "))
    out = []
    for s in sents:
        if GUIDANCE_RX.search(s) and len(s) < 1200 and not re.search(r"forward-looking statements|safe harbor", s, re.I):
            out.append(s.strip()[:400])
            if len(out) >= limit:
                break
    return out


class SEC8KEarnings(Collector):
    source_id = "sec_edgar"
    ADAPTER_VERSION = "3"  # v2: fact_sentences + numeric_facts from EX-99.1 (MAC r2 gap 28 Oct); v3: headline/GAAP preference, summary-table total revenue (28 Oct night)

    def collect(self, ciks=(), since="2025-01-01", limit_per_cik=4, fetch_exhibit=True, **kw):
        out = []
        for cik in ciks:
            cik = int(cik)
            url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
            r = self.fetch(url, "api_json", accept="application/json")
            j = json.loads(r.body)
            self.check_format("submissions", json_fp(j, only=("$.filings.recent", "$.cik", "$.name", "$.tickers")))
            rec = j["filings"]["recent"]
            n = 0
            for i, form in enumerate(rec["form"]):
                if form not in ("8-K", "8-K/A") or "2.02" not in (rec["items"][i] or "").split(","):
                    continue
                if rec["filingDate"][i] < since:
                    continue
                out.append(self._filing(cik, j, rec, i, fetch_exhibit))
                n += 1
                if n >= limit_per_cik:
                    break
        return out

    def _filing(self, cik, j, rec, i, fetch_exhibit):
        acc = rec["accessionNumber"][i]
        base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/"
        idx_url = base + f"{acc}-index.htm"
        ri = self.fetch(idx_url, "html")
        html = ri.body.decode("utf-8", "replace")
        fp = self.check_format("filing_index", html_fp(html, INDEX_SELECTORS))
        accepted_et, period, docs = parse_index(html)
        flags = []
        acc_utc = accepted_to_utc(accepted_et) if accepted_et else None
        raw = rec.get("acceptanceDateTime", [None] * (i + 1))[i]
        off = None
        if acc_utc and raw:
            off = round((dt.datetime.fromisoformat(raw.replace("Z", "+00:00")) -
                         dt.datetime.fromisoformat(acc_utc)).total_seconds() / 3600, 2)
        ex = next((d for d in docs if d["type"].upper() == "EX-99.1"), None) or \
            next((d for d in docs if re.fullmatch(r"EX-99(\.0?1)?", d["type"].upper())), None)
        payload = {"cik": cik, "company": j.get("name"), "tickers": j.get("tickers", []), "accession": acc,
                   "form": rec["form"][i], "items": rec["items"][i], "filing_date": rec["filingDate"][i],
                   "report_date": rec["reportDate"][i] or period, "accepted_et": accepted_et, "accepted_utc": acc_utc,
                   "submissions_acceptance_raw": raw, "submissions_json_offset_h": off,
                   "primary_document_url": base + rec["primaryDocument"][i], "index_url": idx_url,
                   "ex99_url": ("https://www.sec.gov" + ex["href"]) if ex and ex["href"].startswith("/") else (ex or {}).get("href"),
                   "ex99_type": ex["type"] if ex else None}
        if not ex:
            flags.append("no_ex99")
        rp = None
        if ex and fetch_exhibit:
            rx = self.fetch(payload["ex99_url"], "html")
            text = html_text(rx.body.decode("utf-8", "replace"))
            lines = [l for l in text.splitlines() if len(l) > 15 and len(l.split()) >= 3 and not HEADER_LINE.match(l)]
            rp = fiscal_period(text)
            g = guidance_sentences(text)
            fs = fact_sentences(text)
            fs, nf = merge_table_revenue(fs, numeric_facts(fs), text)
            payload.update({"fact_sentences": fs, "numeric_facts": nf, "ex99_sha256": rx.sha256, "ex99_chars": len(text),
                            "headline": (lines[0] if lines else "")[:300], "fiscal_period": rp,
                            "guidance_sentences": g, "has_guidance_language": bool(g)})
        payload["event_tags"] = tag_filing(payload.get("items") or "", payload.get("headline") or "")
        return self.record(acc, payload, idx_url, ri, fp, "api_json:submissions+html:filing_index+html:ex99_1",
                           published_at=acc_utc, reference_period=rp, flags=flags)

    def validate(self, p):
        errs = []
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", p.get("accession") or ""):
            errs.append("bad accession")
        if "2.02" not in (p.get("items") or ""):
            errs.append("item 2.02 missing")
        if not p.get("accepted_utc"):
            errs.append("acceptance time not found on index page (format change?)")
        elif p.get("filing_date"):
            d = (dt.date.fromisoformat(p["accepted_et"][:10]) - dt.date.fromisoformat(p["filing_date"])).days
            if not -1 <= d <= 3:
                errs.append(f"acceptance {p['accepted_et']} inconsistent with filing date {p['filing_date']}")
        if p.get("ex99_url") and "ex99_chars" in p and p["ex99_chars"] < 500:
            errs.append(f"EX-99 text suspiciously short ({p['ex99_chars']} chars)")
        return errs


def earnings_calendar(records, today=None):
    """Realised earnings-release timestamps per CIK (latest vintage per accession) + an explicit naive estimate of the
    next release window from the issuer's own cadence. Flags 'overdue' when the estimate window has passed."""
    today = today or dt.date.today()
    latest = {}
    for r in records:
        latest[r["record_key"]] = r
    by = {}
    for r in latest.values():
        p = r["payload"]
        if p.get("form") == "8-K" and p.get("accepted_utc"):
            by.setdefault(p["cik"], {"company": p.get("company"), "tickers": p.get("tickers"), "releases": []})
            by[p["cik"]]["releases"].append(p["accepted_utc"])
    out = {}
    for cik, v in by.items():
        ts = sorted(set(v["releases"]))
        ds = [dt.datetime.fromisoformat(t).date() for t in ts]
        gaps = [(b - a).days for a, b in zip(ds, ds[1:]) if (b - a).days > 30]
        est = None
        if gaps:
            g = statistics.median(gaps)
            lo, hi = ds[-1] + dt.timedelta(days=g - 10), ds[-1] + dt.timedelta(days=g + 10)
            est = {"window_start": lo.isoformat(), "window_end": hi.isoformat(), "basis": f"median gap {g} d over {len(gaps)} gaps",
                   "status": "overdue" if today > hi else "upcoming" if today < lo else "in_window", "is_estimate": True}
        out[cik] = {**{k: v[k] for k in ("company", "tickers")}, "realised_utc": ts, "next": est}
    return out
