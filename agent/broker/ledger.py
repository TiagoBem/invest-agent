"""ALPACA-PAPER-001 broker ledger: append-only, SHA-256 hash-chained JSONL (agent.common.hashchain). Tamper-evident.

Separate from PAPER-v3-001 (studies/paper/ledger.jsonl), which is never touched by the broker code.
Record types (D-100 §4.6):
  open       {portfolio_id, account_id_sha256, start_cash, rules, benchmark, protocol}
  intent     {cid, trading_date, symbol, side, qty, limit_price, ref_price, ref_source, tif, tier, weight_target, thesis_id,
              signal_ref, sizing}                       <- written BEFORE any submission
  submit     {cid, request_sha256}
  ack        {cid, broker_order_id, status}
  reject     {cid, http_status, message}
  fill       {cid, broker_order_id, symbol, side, qty, price, modelled_cost_usd}   (incremental, from filled_qty deltas)
  fee_adjust {symbol, qty<0}                           (crypto fee deducted in the coin, booked at reconciliation)
  cash_fee   {kind, amount_usd, symbol, ...}            (USD cash from broker activity; D-117 fees, D-158 DIV/INT)
               kind=estimate: {cid, fill_date, rate, source}  USD-quoted crypto sell (fee taken in USD at fill;
                              Alpaca posts the CFEE activity end of day). Open until a posted activity settles it.
                              amount_usd < 0.
               kind=activity: {activity_id, activity_type, activity_date, settles:[cid]}  posted CFEE/FEE/DIV/INT
                              with a non-zero net_amount; reverses the estimates it settles and books the broker
                              amount (fees debit; DIV/INT credit).
  order_end  {cid, status}                              (canceled / expired / done)
  mark       {equity, cash, long_market_value, peak_equity, drawdown, shadow_equity, cum_modelled_cost}
  reconcile  {ok, diffs}
  kill / rearm {reason}
  cycle      {trading_date, phase, mode, n_intents, n_submitted, status}
  protocol   {protocol_id, path, sha256}          (append-only adoption of a later protocol; open is never rewritten)
  postmortem {path, loss_streak}                  (resets the consecutive-loss brake)
State is always replayed from the chain. `state(extra=...)` replays unsaved records in memory (dry-run fills)."""
from __future__ import annotations

import hashlib
from pathlib import Path

from ..common import hashchain
from ..common.timeutil import iso_lisbon, iso_utc, now_utc

PORTFOLIO_ID = "ALPACA-PAPER-001"
DEFAULT = Path(__file__).resolve().parents[2] / "studies/paper/broker_ALPACA-PAPER-001.jsonl"


def norm(sym: str) -> str:
    return sym.replace("/", "").upper()


def fill_fingerprint(rec: dict) -> str:
    """Identity of one fill delta. A second append with this hash does not move cash or quantity."""
    body = {"cid": rec.get("cid"), "symbol": rec.get("symbol"), "side": rec.get("side"),
            "qty": rec.get("qty"), "price": rec.get("price")}
    return hashlib.sha256(hashchain.canonical_json(body)).hexdigest()


def cid_for(intent: dict) -> str:
    keys = ("portfolio_id", "trading_date", "phase", "symbol", "side", "qty", "limit_price", "seq")
    return "ia-" + hashlib.sha256(hashchain.canonical_json({k: intent.get(k) for k in keys})).hexdigest()[:29]


class BrokerLedger:
    def __init__(self, path: Path = DEFAULT):
        self.path = Path(path)

    def entries(self):
        return hashchain.read_entries(self.path)

    def verify(self):
        return hashchain.verify(self.path)

    def append(self, rec: dict):
        t = now_utc()
        rec = {"portfolio_id": PORTFOLIO_ID, **rec, "created_at_utc": iso_utc(t), "created_at_lisbon": iso_lisbon(t)}
        return hashchain.append(self.path, rec)

    def state(self, extra=()):
        es = list(self.entries()) + list(extra or ())
        op = next((e for e in es if e["record_type"] == "open"), None)
        st = {"open": op, "cash": float(op["start_cash"]) if op else 0.0, "positions": {}, "orders": {}, "peak_equity": float(op["start_cash"]) if op else 0.0,
              "cum_modelled_cost": 0.0, "killed": None, "cycles": [], "marks": [], "loss_streak": 0,
              "protocol_rec": None, "postmortem": None, "fee_estimates": {}, "fee_estimate_cids": set(),
              "fee_activity_ids": set(), "fill_fingerprints": set()}
        for e in es:
            t = e["record_type"]
            if t == "intent":
                st["orders"][e["cid"]] = {"intent": e, "status": "intent", "filled_qty": 0.0, "filled_value": 0.0, "broker_order_id": None, "ended": False}
            elif t == "submit":
                st["orders"][e["cid"]]["status"] = "submitted"
            elif t == "ack":
                o = st["orders"][e["cid"]]
                o.update(status=e["status"], broker_order_id=e["broker_order_id"])
            elif t == "reject":
                st["orders"][e["cid"]].update(status="rejected", ended=True)
            elif t == "fill":
                fp = e.get("fill_fingerprint")
                if fp:
                    if fp in st["fill_fingerprints"]:
                        continue
                    st["fill_fingerprints"].add(fp)
                o = st["orders"][e["cid"]]
                o["filled_qty"] += e["qty"]
                o["filled_value"] += e["qty"] * e["price"]
                s = norm(e["symbol"])
                sign = 1 if e["side"] == "buy" else -1
                p = st["positions"].setdefault(s, {"qty": 0.0, "cost": 0.0})
                if sign > 0:
                    p["cost"] += e["qty"] * e["price"]
                elif p["qty"] > 0:
                    avg = p["cost"] / p["qty"]
                    if e["price"] < avg - 1e-9:
                        st["loss_streak"] += 1
                    else:
                        st["loss_streak"] = 0
                    p["cost"] *= max(0.0, 1 - e["qty"] / p["qty"])
                p["qty"] += sign * e["qty"]
                st["cash"] -= sign * e["qty"] * e["price"] + e.get("fee_usd", 0.0)
                st["cum_modelled_cost"] += e.get("modelled_cost_usd", 0.0)
                if abs(p["qty"]) < 1e-9:
                    st["positions"].pop(s)
            elif t == "fee_adjust":                      # crypto fee taken in the received coin (broker qty < filled qty)
                p = st["positions"].setdefault(norm(e["symbol"]), {"qty": 0.0, "cost": 0.0})
                p["qty"] += e["qty"]
                if abs(p["qty"]) < 1e-9:
                    st["positions"].pop(norm(e["symbol"]))
            elif t == "cash_fee":                        # USD-side fee (D-117); amount_usd < 0 is a debit
                if e.get("kind") == "estimate":
                    if e["cid"] in st["fee_estimate_cids"]:  # never double-book one fill's estimate
                        continue
                    st["fee_estimate_cids"].add(e["cid"])
                    st["fee_estimates"][e["cid"]] = {"symbol": norm(e.get("symbol", "")), "fill_date": e.get("fill_date"),
                                                     "amount_usd": float(e["amount_usd"])}
                    st["cash"] += float(e["amount_usd"])
                elif e.get("kind") == "activity":
                    if e["activity_id"] in st["fee_activity_ids"]:
                        continue
                    st["fee_activity_ids"].add(e["activity_id"])
                    for c in e.get("settles") or ():
                        est = st["fee_estimates"].pop(c, None)
                        if est:
                            st["cash"] -= est["amount_usd"]
                    st["cash"] += float(e["amount_usd"])
            elif t == "order_end":
                st["orders"][e["cid"]].update(status=e["status"], ended=True)
            elif t == "mark":
                st["peak_equity"] = max(st["peak_equity"], e["equity"])
                st["marks"].append(e)
            elif t == "kill":
                st["killed"] = e["reason"]
            elif t == "rearm":
                st["killed"] = None
            elif t == "cycle":
                st["cycles"].append(e)
            elif t == "protocol":
                st["protocol_rec"] = e
            elif t == "postmortem":
                st["loss_streak"] = 0
                st["postmortem"] = e
        return st

    def append_fill(self, rec: dict):
        """Append a fill once. The same fingerprint is a no-op so a replay cannot double-book it."""
        rec = dict(rec)
        rec["record_type"] = "fill"
        rec["fill_fingerprint"] = fill_fingerprint(rec)
        for e in self.entries():
            if e.get("record_type") != "fill":
                continue
            if e.get("fill_fingerprint") == rec["fill_fingerprint"]:
                return None
            if (e.get("cid") == rec.get("cid") and e.get("qty") == rec.get("qty")
                    and e.get("price") == rec.get("price") and e.get("side") == rec.get("side")):
                return None
        return self.append(rec)

    def submits_on(self, trading_date: str) -> int:
        """Entry orders already sent today. Exits do not consume the daily order cap (D-128)."""
        st = self.state()
        return sum(1 for o in st["orders"].values()
                   if o["intent"]["trading_date"] == trading_date and o["status"] != "intent"
                   and o["intent"].get("side") == "buy")

    def notional_on(self, trading_date: str) -> float:
        """Entry notional already sent today. Exits do not consume the daily turnover cap (D-128)."""
        st = self.state()
        return sum(o["intent"]["qty"] * o["intent"]["limit_price"] for o in st["orders"].values()
                   if o["intent"]["trading_date"] == trading_date and o["status"] not in ("intent", "rejected")
                   and o["intent"].get("side") == "buy")
