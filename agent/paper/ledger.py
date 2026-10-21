"""Paper-portfolio ledger: append-only, SHA-256 hash-chained JSONL (agent.common.hashchain). Tamper-evident.

Record types:
  open     {portfolio_id, notional_eur, rules, benchmark}
  entry    {position_id, asset, side, qty, price, price_ccy, fx_eur, eur_amount, date, price_source, thesis, grade,
            label (validated|exploratory), prob, expected_range, sizing, review_rule}
  mark     {date, prices {asset: (price, ccy, source, date)}, fx_eur, equity_eur, benchmark_eur, peak_eur, drawdown}
  exit     {position_id, date, price, fx_eur, pnl_eur, reason}
Positions are in units of the asset; EUR values use the ECB reference rate of the price date (USD assets).
State is always REPLAYED from the chain, never stored separately."""
from __future__ import annotations

from pathlib import Path

from ..common import hashchain
from ..common.timeutil import iso_lisbon, iso_utc, now_utc

DEFAULT = Path(__file__).resolve().parents[2] / "studies/paper/ledger.jsonl"


class PaperLedger:
    def __init__(self, path: Path = DEFAULT):
        self.path = Path(path)

    def entries(self):
        return hashchain.read_entries(self.path) if self.path.exists() else []

    def _append(self, rec):
        t = now_utc()
        rec.update(created_at_utc=iso_utc(t), created_at_lisbon=iso_lisbon(t))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return hashchain.append(self.path, rec)

    def verify(self):
        return hashchain.verify(self.path)

    def open(self, portfolio_id, notional_eur, rules: dict, benchmark: dict):
        if any(e["record_type"] == "open" for e in self.entries()):
            raise ValueError("portfolio already opened")
        return self._append({"record_type": "open", "portfolio_id": portfolio_id, "notional_eur": notional_eur, "rules": rules,
                             "benchmark": benchmark})

    def enter(self, **kw):
        st = self.state()
        if kw["position_id"] in st["positions"]:
            raise ValueError("position id exists")
        if st["cash_eur"] + 1e-6 < kw["eur_amount"]:
            raise ValueError("not enough paper cash")
        return self._append({"record_type": "entry", **kw})

    def exit(self, position_id, date, price, fx_eur, reason):
        st = self.state()
        p = st["positions"].get(position_id)
        if not p:
            raise ValueError("unknown or closed position")
        value = p["qty"] * price * fx_eur * (1 if p["side"] == "long" else -1)
        pnl = value - p["eur_amount"] * (1 if p["side"] == "long" else -1)
        return self._append({"record_type": "exit", "position_id": position_id, "date": date, "price": price, "fx_eur": fx_eur,
                             "proceeds_eur": value, "pnl_eur": pnl, "reason": reason})

    def mark(self, date, prices: dict, fx_eur: dict, benchmark_eur: float | None):
        st = self.state()
        eq = st["cash_eur"]
        detail = {}
        for pid, p in st["positions"].items():
            px = prices.get(p["asset"])
            if px is None:
                px_eur = p["last_eur_value"]
            else:
                px_eur = p["qty"] * px * fx_eur.get(p["price_ccy"], 1.0)
            detail[pid] = px_eur
            eq += px_eur
        peak = max([st["peak_eur"], eq])
        return self._append({"record_type": "mark", "date": date, "prices": prices, "fx_eur": fx_eur, "position_values_eur": detail,
                             "equity_eur": eq, "benchmark_eur": benchmark_eur, "peak_eur": peak, "drawdown": eq / peak - 1})

    def state(self):
        es = self.entries()
        op = next((e for e in es if e["record_type"] == "open"), None)
        st = {"open": op, "cash_eur": op["notional_eur"] if op else 0.0, "positions": {}, "closed": [], "marks": [],
              "peak_eur": op["notional_eur"] if op else 0.0}
        for e in es:
            t = e["record_type"]
            if t == "entry":
                st["cash_eur"] -= e["eur_amount"]
                st["positions"][e["position_id"]] = {**e, "last_eur_value": e["eur_amount"]}
            elif t == "exit":
                p = st["positions"].pop(e["position_id"])
                st["cash_eur"] += e["proceeds_eur"]
                st["closed"].append({**p, "exit": e})
            elif t == "mark":
                for pid, v in e["position_values_eur"].items():
                    if pid in st["positions"]:
                        st["positions"][pid]["last_eur_value"] = v
                st["marks"].append(e)
                st["peak_eur"] = max(st["peak_eur"], e["peak_eur"])
        st["equity_eur"] = st["cash_eur"] + sum(p["last_eur_value"] for p in st["positions"].values())
        st["drawdown"] = st["equity_eur"] / st["peak_eur"] - 1 if st["peak_eur"] else 0.0
        return st
