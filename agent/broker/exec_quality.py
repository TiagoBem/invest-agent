"""Execution quality and protocol-bet cost ledger (D-155; alert hygiene + per-name cost in D-162).

Read-only on studies/paper/broker_ALPACA-PAPER-001.jsonl. Per fill: slippage vs the decision reference (intent
ref_price, else limit) in bps (positive = worse for us), delay intent -> fill, modelled cost. Per tactical day trade
(intent carries pre_debate_p / day_trade): gross P&L, modelled round-trip cost, net.

Alert when slippage exceeds 2× the *per-symbol* expected cost from `cost_model` (not a flat 10 bps).
Historical breaches stay in `alert_summary`; `alerts` lists only new keys that have not yet been written
to reports/alpaca_paper/exec_quality_alert_seen.json.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from .cost_model import cost_bps

LEDGER = Path("studies") / "paper" / "broker_ALPACA-PAPER-001.jsonl"
SEEN = Path("reports") / "alpaca_paper" / "exec_quality_alert_seen.json"


def _rows(base: Path) -> list[dict]:
    p = Path(base) / LEDGER
    out = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")[:32])
    except ValueError:
        return None


def _load_seen(base: Path) -> set[str]:
    p = Path(base) / SEEN
    if not p.exists():
        return set()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if isinstance(data, list):
        return {str(x) for x in data}
    return set(data.get("keys") or [])


def _write_seen(base: Path, keys: set[str]) -> None:
    p = Path(base) / SEEN
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(sorted(keys), indent=1) + "\n", encoding="utf-8")


def report(base: Path, since: str = "2026-10-28") -> dict:
    rows = _rows(base)
    intents = {r["cid"]: r for r in rows if r.get("record_type") == "intent" and r.get("cid")}
    fills = [r for r in rows if r.get("record_type") == "fill" and str(r.get("created_at_lisbon", ""))[:10] >= since]
    per, all_alerts = [], []
    seen = _load_seen(base)
    for f in fills:
        it = intents.get(f.get("cid")) or {}
        ref = it.get("ref_price") or it.get("limit_price")
        px = float(f["price"])
        slip = None
        if ref:
            sgn = 1 if f.get("side") == "buy" else -1
            slip = round(sgn * (px - float(ref)) / float(ref) * 1e4, 2)
        t0, t1 = _ts(it.get("created_at_utc")), _ts(f.get("broker_filled_at") or f.get("created_at_utc"))
        delay = round((t1 - t0).total_seconds(), 1) if t0 and t1 else None
        if delay is not None and delay < 0:
            delay = None  # intent recorded after the fill (manual ORQ close on 2 Nov): not a measurable delay
        expected = cost_bps(f.get("symbol") or "", price=px,
                            asset_class=it.get("asset_class") or "us_equity")
        stored = it.get("modelled_cost_bps")
        row = {"date": str(f.get("created_at_lisbon"))[:10], "symbol": f.get("symbol"), "side": f.get("side"),
               "phase": it.get("phase"), "price": px, "ref": ref, "slippage_bps": slip, "delay_s": delay,
               "modelled_cost_usd": f.get("modelled_cost_usd"), "expected_cost_bps": expected,
               "stored_cost_bps": None if stored is None else float(stored),
               "tactical": it.get("pre_debate_p") is not None or bool(it.get("day_trade"))}
        per.append(row)
        if slip is not None and slip > 2 * expected:
            key = f"{row['date']} {row['symbol']} {row['side']}: slippage {slip} bps"
            all_alerts.append({"key": key, "date": row["date"], "symbol": row["symbol"], "side": row["side"],
                               "slippage_bps": slip, "expected_cost_bps": expected,
                               "threshold_bps": round(2 * expected, 2)})
    new = [a for a in all_alerts if a["key"] not in seen]
    alert_lines = [f"{a['key']} > 2x expected {a['expected_cost_bps']} bps" for a in new]
    by_symbol: dict[str, int] = {}
    for a in all_alerts:
        by_symbol[str(a["symbol"])] = by_symbol.get(str(a["symbol"]), 0) + 1
    trades = {}
    for r in per:
        if r["tactical"] or (r["phase"] in ("midday", "close") and r["side"] == "sell"):
            trades.setdefault((r["date"], r["symbol"]), []).append(r)
    bets = []
    for (d, s), rs in sorted(trades.items()):
        buys = [r for r in rs if r["side"] == "buy"]
        sells = [r for r in rs if r["side"] == "sell"]
        if not buys or not sells:
            continue
        qty = sum(float(f["qty"]) for f in fills if f.get("symbol") == s and str(f.get("created_at_lisbon"))[:10] == d
                  and f.get("side") == "buy")
        gross = (sum(r["price"] for r in sells) / len(sells) - sum(r["price"] for r in buys) / len(buys)) * qty
        cost = sum(float(r["modelled_cost_usd"] or 0) for r in rs)
        bets.append({"date": d, "symbol": s, "qty": round(qty, 6), "gross_usd": round(gross, 4),
                     "modelled_cost_usd": round(cost, 4), "net_usd": round(gross - cost, 4)})
    tot = {k: round(sum(b[k] for b in bets), 4) for k in ("gross_usd", "modelled_cost_usd", "net_usd")}
    slips = [r["slippage_bps"] for r in per if r["slippage_bps"] is not None]
    return {"schema": "exec_quality/2", "since": since, "fills": len(per),
            "mean_slippage_bps": round(sum(slips) / len(slips), 2) if slips else None,
            "mean_delay_s": round(sum(r["delay_s"] for r in per if r["delay_s"] is not None) /
                                  max(1, sum(1 for r in per if r["delay_s"] is not None)), 1),
            "protocol_bets": bets, "protocol_bets_total": tot,
            "alerts": alert_lines,
            "alert_summary": {"new_count": len(new), "previously_reported": len(all_alerts) - len(new),
                              "total": len(all_alerts), "by_symbol": by_symbol, "all": all_alerts},
            "per_fill": per}


def _write(base: Path, rep: dict) -> Path:
    p = Path(base) / "reports" / "alpaca_paper" / "exec_quality.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    seen = _load_seen(base)
    seen.update(a["key"] for a in (rep.get("alert_summary") or {}).get("all") or [])
    _write_seen(base, seen)
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--since", default="2026-10-28")
    ap.add_argument("--write", action="store_true", help="write reports/alpaca_paper/exec_quality.json")
    a = ap.parse_args(argv)
    rep = report(Path(a.base_dir), a.since)
    if a.write:
        _write(Path(a.base_dir), rep)
    printable = {k: v for k, v in rep.items() if k != "per_fill"}
    print(json.dumps(printable, indent=1))
    return 1 if rep["alerts"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
