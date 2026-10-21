"""End-to-end price-ready pipeline for the blocked event hypotheses (H-EV1..5) and the new price-dependent ideas
(NT/10-K/A distress -> returns, F2 revenue surprise -> returns). Given ANY PriceProvider + SymbolMap it builds PIT
event lists from the SEC-derived datasets, fetches raw bars + corporate actions, builds total returns, and runs
agent.studies.event_study (entry strictly after availability; CAR/BHAR; date-clustered t). Benchmark: a market proxy
series supplied by the caller (size/BM-matched benchmarks need the same provider's universe; planned).
Runs today only with a synthetic provider in tests; real runs need Tiago's approval of a provider."""
import gzip
import json

from ..studies import event_study as ES
from .total_return import total_returns

DERIVED = "/workspace/data-cache/sec/derived"


def events_insider_clusters(rows, min_filings=2):
    """H-EV1: officer/director open-market buys, >= min_filings buy filings in the record (30-day clustering is applied
    upstream in sec_events), available the day after filing."""
    return [{"id": f"EV1:{r['cik']}:{r['filed']}", "cik": int(r["cik"]), "avail_date": r["available_utc"][:10], "sign": 1}
            for r in rows if (r["officer_buy"] or r["director_buy"]) and r["n_buy_filings"] >= min_filings and not r["amend"]]


def events_quintile(rows, key, top_sign, q=0.2):
    """H-EV3 (buyback_to_assets, +1) / H-EV4 (net_issuance_ln, -1): top quintile by year of filing, PIT (cross-section
    formed from filings of the same calendar year up to the event date is approximated by the full year -> flagged)."""
    by = {}
    for r in rows:
        if r.get(key) is not None:
            by.setdefault(r["filed"][:4], []).append(r)
    out = []
    for y, xs in by.items():
        xs.sort(key=lambda r: r[key])
        cut = xs[int(len(xs) * (1 - q))][key] if xs else None
        out += [{"id": f"{key}:{r['cik']}:{r['filed']}", "cik": int(r["cik"]), "avail_date": r["available_utc"][:10], "sign": top_sign,
                 "pit_note": "yearly cutoff uses the whole filing year (look-ahead in the threshold only)"} for r in xs if r[key] >= cut]
    return out


def events_nt(rows):
    """NT 10-K / NT 10-Q distress: short/underweight after the NT filing (available next day)."""
    from datetime import date, timedelta
    return [{"id": f"NT:{r['cik']}:{r['filed']}", "cik": int(r["cik"]), "avail_date": (date.fromisoformat(r["filed"]) + timedelta(1)).isoformat(),
             "sign": -1} for r in rows]


def load_jsonl(name):
    with gzip.open(f"{DERIVED}/{name}", "rt") as f:
        return [json.loads(l) for l in f]


def run(events, provider, symbols, bench_symbol, start, end, h=21, cost=0.005):
    """-> {summary, coverage, issues}. Fetches each needed symbol once; caches bars in memory only."""
    cache, issues = {}, []

    def series(sym):
        if sym not in cache:
            bars = provider.daily_bars(sym, start, end)
            rets, flags = total_returns(bars, provider.splits(sym, start), provider.dividends(sym, start))
            issues.extend({"symbol": sym, **f} for f in flags)
            cache[sym] = rets
        return cache[sym]

    bench = series(bench_symbol)
    res = []
    for e in events:
        sym = symbols.symbol_at(e["cik"], e["avail_date"])
        if not sym:
            continue
        ev = dict(e, security=sym)
        res.append(ES.abnormal(ev, series, lambda _s: bench, h))
    return {"summary": ES.summarise(res, "car", cost), "coverage": symbols.coverage(events), "issues": issues[:50],
            "n_issues": len(issues), "provider": provider.name, "licence": provider.licence, "calls": getattr(provider, "calls", None)}
