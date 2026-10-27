"""One accelerated week: point-in-time packet, deterministic decision, orchestrator settlement.

The decision function receives a packet, never the corpus. Settlement uses a return
only on the week its publication time has been reached. Market weight is set when a
new month becomes visible and held until the next monthly print (JKP is monthly;
intra-month P&L is not invented).
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from agent.core.pit import LeakageError
from agent.paper.sizing import exploratory_edge, size

from .clock import mode_for, next_month, single_stock_bar
from .corpus import Corpus, GdeltBucket, Point, latest, visible_gdelt, visible_points


def _std(xs: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mu = sum(xs) / n
    var = sum((x - mu) ** 2 for x in xs) / (n - 1)
    return math.sqrt(var)


def _iso(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def build_packet(corpus: Corpus, as_of: datetime, experience: list[dict]) -> dict:
    mkt = visible_points(corpus.mkt, corpus._mkt_pubs, as_of)
    cpi = visible_points(corpus.cpi, corpus._cpi_pubs, as_of)
    ust = visible_points(corpus.ust, corpus._ust_pubs, as_of)
    fx = visible_points(corpus.fx, corpus._fx_pubs, as_of)
    gdelt = visible_gdelt(corpus, as_of)
    for p in (*mkt, *cpi, *ust, *fx):
        if p.pub > as_of:
            raise LeakageError(p.series)
    week_start = (as_of.date() - timedelta(days=6)).isoformat()
    week_end = as_of.date().isoformat()
    if gdelt:
        in_window = [g for g in gdelt if week_start <= g.sql <= week_end]
        week_n = sum(g.n for g in in_window)
        week_conflict = sum(g.conflict for g in in_window)
        week_events = week_n  # measured zero is allowed once any row is published
    else:
        in_window = []
        week_n = None
        week_conflict = None
        week_events = None
    cpi_yoy = _yoy(cpi)
    mode = mode_for(as_of.date())
    iex = None
    gaps = []
    if not mkt:
        gaps.append("mkt")
    if cpi_yoy is None:
        gaps.append("cpi")
    if not ust:
        gaps.append("ust_10y")
    if not fx:
        gaps.append("eurusd")
    if not gdelt:
        gaps.append("gdelt_unpublished")
    elif max(g.sql for g in gdelt) < week_start:
        # The loaded files have no event-day in this window. Zero rows is a count, not "the week was quiet".
        gaps.append("gdelt_corpus_has_no_events_this_week")
    if mode == "full":
        iex = single_stock_bar(as_of, "IEX")
        if iex is None:
            gaps.append("iex_bars_not_loaded")
    return {
        "as_of": _iso(as_of),
        "mode": mode,
        "mkt_tail": [{"obs": p.obs, "value": p.value, "pub": _iso(p.pub)} for p in mkt[-12:]],
        "mkt_n": len(mkt),
        "cpi_yoy": cpi_yoy,
        "ust_10y": None if not ust else ust[-1].value,
        "eurusd": None if not fx else fx[-1].value,
        "gdelt_rows_visible": len(gdelt),
        "gdelt_week_events": week_events,
        "gdelt_week_conflict": week_conflict,
        "experience_n": len(experience),
        "experience_tail": experience[-5:],
        "gaps": gaps,
        "iex": iex,
    }


def _yoy(cpi: list[Point]) -> float | None:
    if len(cpi) < 13:
        return None
    last = cpi[-1]
    # same calendar month a year earlier, already inside the visible slice
    want = f"{int(last.obs[:4]) - 1}{last.obs[4:7]}"
    prev = [p for p in cpi if p.obs[:7].replace("-", "") == want or p.obs[:7] == f"{int(last.obs[:4]) - 1}-{last.obs[5:7]}"]
    if not prev or not prev[-1].value:
        return None
    return last.value / prev[-1].value - 1.0


def _geo_history(corpus: Corpus, as_of: datetime, n_weeks: int = 52) -> list[dict]:
    """Weekly conflict shares for weeks that already had a published corpus. No fill for missing weeks."""
    gdelt = visible_gdelt(corpus, as_of)
    if not gdelt:
        return []
    out = []
    end = as_of.date()
    for k in range(n_weeks, 0, -1):
        wend = end - timedelta(days=7 * (k - 1))
        wstart = wend - timedelta(days=6)
        rows = [g for g in gdelt if wstart.isoformat() <= g.sql <= wend.isoformat()]
        n = sum(g.n for g in rows)
        if n <= 0:
            continue
        out.append({"week_end": wend.isoformat(), "n": n, "share": sum(g.conflict for g in rows) / n})
    return out


def decide_market(packet: dict, nav: float, peak: float) -> dict:
    tail = packet["mkt_tail"]
    if len(tail) < 12 or packet["mkt_n"] < 12:
        return {"action": "abstain", "weight": 0.0, "earns": None, "reason": "fewer_than_12_published_months",
                "p_up": None, "model": "M0_deterministic"}
    rets = [p["value"] for p in tail[-12:]]
    vol_m = _std(rets)
    vol_ann = vol_m * math.sqrt(12)
    mom = sum(rets)
    if vol_ann <= 0:
        return {"action": "abstain", "weight": 0.0, "earns": None, "reason": "zero_vol",
                "p_up": None, "model": "M0_deterministic"}
    score = max(-1.0, min(1.0, mom / vol_ann))
    mu = exploratory_edge(score, vol_ann)
    dd = (nav / peak - 1.0) if peak else 0.0
    sized = size(mu, vol_ann, "exploratory", dd)
    weight = float(sized["weight"])
    share = packet.get("gdelt_week_conflict")
    n_ev = packet.get("gdelt_week_events")
    overlay = None
    if n_ev and share is not None and n_ev >= 20:
        # caller passes threshold via packet key set below; overlay applied in run_week
        pass
    earns = next_month(tail[-1]["obs"][:7])
    if weight > 0:
        p_up = 0.55
    elif weight < 0:
        p_up = 0.45
    else:
        p_up = 0.50
    return {"action": "set", "weight": weight, "earns": earns, "reason": "m0_12m_momentum",
            "p_up": p_up, "model": "M0_deterministic", "mom": mom, "vol_ann": vol_ann,
            "score": score, "drawdown": dd, "sizing": sized, "overlay": overlay}


def run_week(corpus: Corpus, as_of: datetime, book: dict, experience: list[dict], prev: datetime | None) -> dict:
    if prev is not None and as_of <= prev:
        raise LeakageError(f"clock refused to move backward or stall: {as_of.isoformat()} <= {prev.isoformat()}")
    new_mkt = [p for p in visible_points(corpus.mkt, corpus._mkt_pubs, as_of)
               if prev is None or p.pub > prev]
    settled = []
    if book.get("earns"):
        hit_pts = [p for p in new_mkt if p.obs[:7] == book["earns"]]
        if hit_pts:
            pt = hit_pts[-1]
            w = float(book["weight"])
            ret = pt.value
            pnl = w * ret
            book["nav"] = book["nav"] * (1.0 + pnl)
            book["peak"] = max(book["peak"], book["nav"])
            p_up = book.get("p_up")
            outcome_up = 1.0 if ret > 0 else (0.0 if ret < 0 else None)
            brier = None if p_up is None or outcome_up is None else (p_up - outcome_up) ** 2
            hit = None
            if outcome_up is not None and w != 0:
                hit = (w > 0 and ret > 0) or (w < 0 and ret < 0)
            elif outcome_up is not None and w == 0:
                hit = None
            rec = {"kind": "market", "month": book["earns"], "ret": ret, "weight": w, "pnl_frac": pnl,
                   "p_up": p_up, "brier": brier, "hit": hit, "reveal_at": _iso(pt.pub), "model": "M0_deterministic"}
            settled.append(rec)
            experience.append(rec)
            book["earns"] = None
    geo_settled = _settle_geo(book, corpus, as_of)
    if geo_settled:
        settled.append(geo_settled)
        experience.append(geo_settled)

    packet = build_packet(corpus, as_of, experience)
    # conflict-share history uses only rows already visible
    hist = _geo_history(corpus, as_of)
    packet["geo_hist_n"] = len(hist)
    mode = packet["mode"]
    if book.get("earns") is None:
        decision = decide_market(packet, book["nav"], book["peak"])
        if decision["action"] == "set":
            share = None
            if packet["gdelt_week_events"]:
                share = packet["gdelt_week_conflict"] / packet["gdelt_week_events"]
            prior = [h["share"] for h in hist if h["week_end"] < as_of.date().isoformat()]
            if share is not None and len(prior) >= 8:
                prior_sorted = sorted(prior)
                med = prior_sorted[len(prior_sorted) // 2]
                if share > med:
                    decision["weight"] *= 0.5
                    decision["overlay"] = "geo_conflict_above_median_half_weight"
                    decision["sizing"] = dict(decision["sizing"], weight=decision["weight"],
                                               notes=list(decision["sizing"].get("notes") or []) + [decision["overlay"]])
        book["weight"] = decision["weight"]
        book["earns"] = decision["earns"]
        book["p_up"] = decision["p_up"]
        market_action = decision
    else:
        market_action = {"action": "hold", "weight": book["weight"], "earns": book["earns"],
                         "p_up": book.get("p_up"), "model": "M0_deterministic", "reason": "awaiting_monthly_print"}

    geo_call = _geo_call(packet, hist)
    book["geo_pending"] = geo_call
    shock, shock_reasons = _shock(corpus, as_of, prev, settled, new_mkt, packet)
    if mode == "full":
        # explicit gate: allowed to ask, not allowed to invent
        single_stock_bar(as_of, "IEX")
    return {
        "record_type": "week",
        "as_of": _iso(as_of),
        "mode": mode,
        "gaps": packet["gaps"],
        "market": {k: market_action[k] for k in market_action if k != "sizing"} | (
            {"sizing_weight": market_action["sizing"]["weight"], "sizing_notes": market_action["sizing"].get("notes")}
            if "sizing" in market_action else {}),
        "geo": geo_call,
        "settled": settled,
        "shock": shock,
        "shock_reasons": shock_reasons,
        "nav": book["nav"],
        "peak": book["peak"],
        "drawdown": book["nav"] / book["peak"] - 1.0,
        "gdelt_rows_visible": packet["gdelt_rows_visible"],
        "gdelt_week_events": packet["gdelt_week_events"],
        "ust_10y": packet["ust_10y"],
        "cpi_yoy": packet["cpi_yoy"],
        "eurusd": packet["eurusd"],
        "leakage_ok": True,
    }


def _settle_geo(book, corpus, as_of) -> dict | None:
    pending = book.get("geo_pending")
    if not pending or pending.get("status") != "call":
        return None
    gdelt = visible_gdelt(corpus, as_of)
    wstart = (as_of.date() - timedelta(days=6)).isoformat()
    wend = as_of.date().isoformat()
    rows = [g for g in gdelt if wstart <= g.sql <= wend and (book.get("as_of") is None or g.pub > book["as_of"])]
    # outcome must be published by this as-of; rows already filtered. Require events in THIS week's sql window.
    n = sum(g.n for g in rows)
    if n < 20:
        book["geo_pending"] = None
        return {"kind": "geo", "status": "unscorable_missing_outcome", "reveal_at": _iso(as_of), "model": "M0_deterministic"}
    share = sum(g.conflict for g in rows) / n
    outcome = 1.0 if share > pending["threshold"] else 0.0
    p = pending["p_above"]
    book["geo_pending"] = None
    return {"kind": "geo", "status": "scored", "share": share, "threshold": pending["threshold"],
            "p_above": p, "outcome_above": outcome, "brier": (p - outcome) ** 2,
            "reveal_at": _iso(as_of), "model": "M0_deterministic"}


def _geo_call(packet: dict, hist: list[dict]) -> dict:
    n = packet["gdelt_week_events"]
    if not packet["gdelt_rows_visible"]:
        return {"status": "gap", "reason": "no_rows_published_by_as_of"}
    if not n or n < 20:
        return {"status": "thin_or_empty", "n": n}
    share = packet["gdelt_week_conflict"] / n
    prior = [h["share"] for h in hist if h["week_end"] < packet["as_of"][:10]]
    if len(prior) < 8:
        return {"status": "thin_history", "n": n, "share": share}
    med = sorted(prior)[len(prior) // 2]
    predict_above = share > med  # persistence: elevated stays elevated
    p_above = 0.55 if predict_above else 0.45
    return {"status": "call", "n": n, "share": share, "threshold": med, "predict_above": predict_above,
            "p_above": p_above, "model": "M0_deterministic"}


def _shock(corpus, as_of, prev, settled, new_mkt, packet) -> tuple[bool, list[str]]:
    reasons = []
    if prev is not None:
        new_g = [g for g in corpus.gdelt if prev < g.pub <= as_of]
        old_g = [g for g in corpus.gdelt if g.pub <= prev]
        if len(new_g) >= 100 and len(old_g) < 10:
            reasons.append("gdelt_corpus_release")
    for s in settled:
        if s.get("kind") == "market" and abs(s["ret"]) >= 0.08:
            reasons.append("large_monthly_return")
    return (bool(reasons), reasons)


def fresh_book() -> dict:
    return {"nav": 1.0, "peak": 1.0, "weight": 0.0, "earns": None, "p_up": None,
            "geo_pending": None, "as_of": None}
