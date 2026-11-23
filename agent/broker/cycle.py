"""One idempotent rebalance cycle for the Alpaca PAPER account (D-101, protocol 002 in D-113).

Order of operations: guards -> account (paper assertion) -> sync fills of our orders -> kill / drawdown checks ->
reconcile -> plan targets -> pre-trade risk gate -> ledger intent (BEFORE submit) -> submit ->
re-sync -> reconcile -> mark -> cycle record -> pt-PT summary.
Dry-run (default unless --submit): talks to the paper API read-only, writes NOTHING (no ledger, no kill file).
Dry-run reconciliation applies unsynced fills in memory so a late fill is not a false kill.
Protocol 001 stays the default. Protocol 002 is selected with --protocol 002. No live host is reachable."""
from __future__ import annotations

import fcntl
import hashlib
import math
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from ..common import hashchain
from ..common.timeutil import LISBON
from . import benchmark, guard, risk, signals
from .alpaca_paper import AlpacaPaper, round_limit
from .http import HTTPError
from .ledger import BrokerLedger, PORTFOLIO_ID, cid_for, norm
from .market_data import AlpacaData, quote_for_risk, reference_price
from . import protocols as PROTO
from .cost_model import cost_bps as modelled_cost_bps
from .nt_band import dollar_band, should_skip_lot
from . import plan_guard

NY = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[2]
PROTOCOL = REPO / "docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md"
SUMMARY_DIR = REPO / "reports/alpaca_paper"
PROTECTIVE_TYPES = {"stop", "stop_limit", "trailing_stop"}
CANCEL_CONFIRM_TRIES = 5
TERMINAL = {"filled", "canceled", "expired", "rejected", "done_for_day", "replaced", "stopped", "suspended"}
COST_BPS = {"us_equity": 10.0, "crypto": 15.0}     # D-100 defaults; live shadow cost uses cost_model (D-162)
CRYPTO_QTY_TOL = 0.005                              # crypto fees may be taken in the received coin
# D-117: a USD-quoted crypto SELL pays the Alpaca fee in USD at the fill; the CFEE activity posts end of day.
# The ledger books an estimate at the tier-1 taker rate and settles it with the posted activity. Until then the
# cash check allows the maker/taker spread on the open estimate only (tier 1: 0.15% maker vs 0.25% taker).
CRYPTO_USD_FEE_EST = 0.0025
CRYPTO_USD_FEE_MIN = 0.0015
# D-158: also DIV (cash dividends) and INT (credit interest). Same once-per-activity-id booking as FEE/CFEE.
FEE_ACTIVITY_TYPES = "CFEE,FEE,DIV,INT"


def _f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def _parse(ts: str) -> datetime:
    """RFC3339 with optional nanoseconds -> aware datetime."""
    import re
    ts = re.sub(r"(\.\d+)", "", ts.strip()).replace("Z", "+00:00")
    return datetime.fromisoformat(ts)


def fee_estimate_record(cid: str, symbol: str, notional: float, filled_at: str | None, source: str = "fill",
                        rate: float = CRYPTO_USD_FEE_EST) -> dict:
    """Ledger `cash_fee` estimate for a USD-side crypto fee (D-117). `fill_date` is the New York date of the fill,
    used to match the CFEE activity Alpaca posts end of day."""
    fd = _parse(filled_at).astimezone(NY).date().isoformat() if filled_at else None
    return {"record_type": "cash_fee", "kind": "estimate", "cid": cid, "symbol": symbol, "fill_date": fd,
            "notional_usd": round(notional, 6), "rate": rate, "amount_usd": -round(abs(notional) * rate, 6), "source": source}


def session_info(clock: dict, now: datetime):
    is_open = bool(clock.get("is_open"))
    nxt_open, nxt_close = _parse(clock["next_open"]), _parse(clock["next_close"])
    if is_open:
        trading_date = now.astimezone(NY).date().isoformat()
        mins_to_close = (nxt_close - now).total_seconds() / 60
        mins_since_open = 390 - mins_to_close if mins_to_close <= 390 else 999   # regular session = 390 min
        return {"is_open": True, "phase": "in_session", "trading_date": trading_date, "mins_since_open": mins_since_open,
                "mins_to_close": mins_to_close}
    return {"is_open": False, "phase": "pre_open", "trading_date": nxt_open.astimezone(NY).date().isoformat(),
            "next_open": clock["next_open"]}


def resolve_phase(protocol_id: str, sess: dict, requested: str) -> str:
    """001 auto keeps pre_open/in_session. 002 auto adds open/midday/close. Explicit midday/close are exit-only."""
    if requested in ("midday", "close"):
        return requested
    if protocol_id != "002":
        return sess["phase"]
    if requested == "open":
        return "open"
    if not sess.get("is_open"):
        return "pre_open"
    if sess.get("mins_to_close", 999) <= 45:
        return "close"
    if sess.get("mins_since_open", 0) >= 90:
        return "midday"
    return "open"


def window_drawdowns(st: dict, equity: float, trading_date: str) -> tuple[float, float]:
    """Day and ISO-week drawdowns versus prior marks. No marks yet -> 0, so a new book is not pre-braked."""
    marks = [m for m in st.get("marks") or [] if m.get("trading_date") and m.get("equity")]
    prior = [m for m in marks if m["trading_date"] < trading_date]
    start = None
    if st.get("open"):
        start = st["open"].get("start_equity", st["open"].get("start_cash"))
    day_base = prior[-1]["equity"] if prior else (start or equity)
    day_dd = equity / day_base - 1 if day_base else 0.0
    try:
        d = datetime.fromisoformat(trading_date).date()
    except ValueError:
        return day_dd, day_dd
    monday = (d - timedelta(days=d.weekday())).isoformat()
    before = [m for m in marks if m["trading_date"] < monday]
    if before:
        week_base = before[-1]["equity"]
    elif prior:
        week_base = prior[0]["equity"]
    else:
        week_base = day_base
    week_dd = equity / week_base - 1 if week_base else 0.0
    return day_dd, week_dd


class Cycle:
    def __init__(self, broker=None, data=None, ledger: BrokerLedger | None = None, paper_ledger=None, submit=False,
                 kill_file: Path | None = None, summary_dir: Path | None = None, now=None, sleep=time.sleep, limits=None,
                 basket_n=signals.BASKET_N, protocol="001", session_phase="auto", debate_dir=None, plan_dir=None):
        self.broker = broker or AlpacaPaper()
        self.data = data or AlpacaData(self.broker.creds)
        self.ledger = ledger or BrokerLedger()
        self.paper_ledger = paper_ledger
        self.submit = submit
        self.kill_file = kill_file or guard.KILL_FILE
        self.summary_dir = Path(summary_dir or SUMMARY_DIR)
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.protocol_id = "002" if str(protocol) in ("002", "ALPACA-PAPER-002") else "001"
        self.protocol_path = PROTO.protocol_path(self.protocol_id)
        self.L = limits if limits is not None else PROTO.limits_for(self.protocol_id)
        self.session_phase = session_phase or "auto"
        self.debate_dir = Path(debate_dir) if debate_dir else None
        self.phase = "pre_open"
        self.sleep, self.basket_n = sleep, basket_n
        self.log, self.plan, self.blocked, self.results, self.recon = [], [], [], [], None
        self.benchmark = None
        self.protocol_meta = None
        self.bar_pool = None
        self.timemachine_notes = []
        self.close_stop_cancels = []
        # D-169: with a plan dir, dry-run saves its plan and submit refuses orders the dry-run did not show.
        self.plan_dir = Path(plan_dir) if plan_dir else None
        self.plan_guard = None

    # ---------------- helpers ----------------
    def _rec(self, rec):
        if self.submit:
            return self.ledger.append(rec)
        return None

    def _open_if_needed(self, acct):
        if self.ledger.state()["open"]:
            return
        proto = hashlib.sha256(self.protocol_path.read_bytes()).hexdigest() if self.protocol_path.exists() else None
        decisions = ["D-093", "D-096", "D-100", "D-101", "D-103"]
        if self.protocol_id == "002":
            decisions = decisions + ["D-113", "D-114"]
        self._rec({"record_type": "open", "start_cash": _f(acct["cash"]), "start_equity": _f(acct["equity"]),
                   "account_id_sha256": hashlib.sha256(acct["account_number"].encode()).hexdigest(),
                   "account_currency": acct.get("currency"), "alpaca_multiplier": acct.get("multiplier"),
                   "rules": {**self.L.as_dict(), "decisions": decisions, "long_only": True,
                             "order_type": "limit; stop-limit exits on 002", "basket_n": self.basket_n,
                             "protocol_id": f"ALPACA-PAPER-{self.protocol_id}"},
                   "benchmark": {"id": "SPY", "note": "SPY price return from Alpaca IEX (in-memory) vs equity"},
                   "protocol": {"protocol_id": f"ALPACA-PAPER-{self.protocol_id}",
                                "path": str(self.protocol_path.relative_to(REPO)), "sha256": proto}})

    def _note_protocol(self):
        """Record the protocol hash. Fresh books already stored it on `open`. An existing 001 book gets an
        append-only `protocol` record. Dry-run stores the meta in memory and writes nothing."""
        sha = hashlib.sha256(self.protocol_path.read_bytes()).hexdigest() if self.protocol_path.exists() else None
        meta = {"protocol_id": f"ALPACA-PAPER-{self.protocol_id}", "path": str(self.protocol_path.relative_to(REPO)), "sha256": sha}
        self.protocol_meta = meta
        if not self.submit or not sha:
            return
        st = self.ledger.state()
        cur = st.get("protocol_rec") or (st.get("open") or {}).get("protocol") or {}
        if cur.get("sha256") == sha and cur.get("path") == meta["path"]:
            return
        self._rec({"record_type": "protocol", **meta})

    def sync_orders(self):
        """Record fill deltas / terminal states for every ledger order that has a broker id and is not terminal.

        Returns the records. Dry-run does not write them (`_rec` is a no-op); the caller passes them to
        `reconcile(..., extra=)` so a late fill is not a false mismatch."""
        st = self.ledger.state()
        records = []
        for cid, o in st["orders"].items():
            if not o["broker_order_id"] or o["ended"]:
                continue
            b = self.broker.order(o["broker_order_id"])
            fq, fp = _f(b.get("filled_qty")), _f(b.get("filled_avg_price"))
            if fq > o["filled_qty"] + 1e-12:
                dq = fq - o["filled_qty"]
                dv = fq * fp - o["filled_value"]
                px = dv / dq if dq else fp
                ac = o["intent"].get("asset_class", "us_equity")
                bps = o["intent"].get("modelled_cost_bps")
                if bps is None:
                    bps = modelled_cost_bps(o["intent"]["symbol"], price=px, asset_class=ac)
                rec = {"record_type": "fill", "cid": cid, "broker_order_id": o["broker_order_id"], "symbol": o["intent"]["symbol"],
                       "side": o["intent"]["side"], "qty": dq, "price": px, "broker_filled_at": b.get("filled_at"),
                       "modelled_cost_usd": dq * px * float(bps) / 1e4}
                if self.submit:
                    written = self.ledger.append_fill(rec)
                    if written is None:
                        continue
                records.append(rec)
                fee = self._fill_fee_estimate(rec, b)
                if fee:
                    records.append(fee)
                    self._rec(fee)
            if b.get("status") in TERMINAL:
                rec = {"record_type": "order_end", "cid": cid, "status": b["status"], "broker_status_at": b.get("updated_at")}
                records.append(rec)
                self._rec(rec)
            elif b.get("status") != o["status"] and self.submit:
                rec = {"record_type": "ack", "cid": cid, "broker_order_id": o["broker_order_id"], "status": b.get("status")}
                records.append(rec)
                self._rec(rec)
        return records + self.sync_fees(records)

    def _fill_fee_estimate(self, rec, b):
        """cash_fee estimate for a USD-quoted crypto sell fill (fee taken in USD), else None."""
        sym = rec["symbol"]
        if rec["side"] != "sell" or "/" not in sym or not sym.upper().endswith("/USD"):
            return None
        return fee_estimate_record(rec["cid"], sym, rec["qty"] * rec["price"], rec.get("broker_filled_at") or b.get("filled_at"),
                                   source="fill")

    def sync_fees(self, pending=()):
        """Book posted USD cash activities (CFEE/FEE/DIV/INT with non-zero net_amount) once each by activity id.
        CFEE may settle open fee estimates of the same symbol filled on or before the activity date (or, when Alpaca
        posts a symbol-less Coin Pair CFEE, the closest open estimate within 50%). DIV/INT are credits (amount_usd > 0)
        with no estimate to settle. Read-only on the broker; returns the records (dry-run: not written; the caller
        passes them to `reconcile(extra=)`). A broker error is logged, never a kill."""
        st = self.ledger.state(() if self.submit else pending)     # submit: pending already written
        if not st["open"]:
            return []
        after = (st["open"].get("created_at_utc") or "")[:10]
        if after:
            after = (datetime.fromisoformat(after) - timedelta(days=1)).date().isoformat()
        try:
            acts = self.broker.activities(FEE_ACTIVITY_TYPES, after=after or None)
        except (HTTPError, AttributeError) as e:
            self.log.append(f"fee activities unavailable: {guard.redact(str(e))[:160]}")
            return []
        records = []
        open_est = dict(st["fee_estimates"])
        for a in sorted(acts or (), key=lambda x: (x.get("date") or "", x.get("id") or "")):
            aid, amt = a.get("id"), _f(a.get("net_amount"))
            if not aid or aid in st["fee_activity_ids"] or abs(amt) < 1e-9 or a.get("status", "executed") != "executed":
                continue
            settles = []
            if a.get("activity_type") == "CFEE" and a.get("symbol"):
                s, d = norm(a["symbol"]), a.get("date") or "9999-12-31"
                settles = sorted(c for c, e in open_est.items() if e["symbol"] == s and (e.get("fill_date") or "") <= d)
                for c in settles:
                    open_est.pop(c)
            elif a.get("activity_type") == "CFEE" and open_est:
                # Alpaca posts the USD-side "Coin Pair Transaction Fee" CFEE without a symbol: settle the one open
                # estimate filled on or before the activity date whose amount is closest (within 50%), so the fee is
                # not counted twice (estimate + activity).
                d = a.get("date") or "9999-12-31"
                cands = [(abs(abs(e["amount_usd"]) - abs(amt)), c) for c, e in open_est.items()
                         if (e.get("fill_date") or "") <= d and abs(abs(e["amount_usd"]) - abs(amt)) <= 0.5 * abs(amt)]
                if cands:
                    c = min(cands)[1]
                    settles = [c]
                    open_est.pop(c)
            rec = {"record_type": "cash_fee", "kind": "activity", "activity_id": aid, "activity_type": a.get("activity_type"),
                   "activity_sub_type": a.get("activity_sub_type"), "activity_date": a.get("date"), "symbol": a.get("symbol"),
                   "amount_usd": amt, "settles": settles, "description": (a.get("description") or "")[:120]}
            records.append(rec)
            self._rec(rec)
        return records

    def reconcile(self, acct=None, extra=None):
        acct = acct or self.broker.account()
        st = self.ledger.state(extra or ())
        bpos = {norm(p["symbol"]): p for p in self.broker.positions()}
        diffs = []
        for s in sorted(set(bpos) | set(st["positions"])):
            bq = _f(bpos.get(s, {}).get("qty"))
            lq = st["positions"].get(s, {}).get("qty", 0.0)
            crypto = bpos.get(s, {}).get("asset_class") == "crypto" or s.endswith("USD") and len(s) <= 7 and s not in ("USD",)
            tol = max(1e-6, CRYPTO_QTY_TOL * abs(lq)) if crypto else 1e-6
            if crypto and 1e-12 < lq - bq <= tol and self.submit:
                self._rec({"record_type": "fee_adjust", "symbol": s, "qty": bq - lq, "note": "crypto fee taken in the coin"})
                lq = bq
            if abs(bq - lq) > tol:
                diffs.append({"symbol": s, "broker_qty": bq, "ledger_qty": lq})
        bc = _f(acct["cash"])
        cash_tol = 0.05 + 0.003 * sum(_f(p.get("cost_basis")) for p in bpos.values() if p.get("asset_class") == "crypto")
        # open USD fee estimates: the real fee may be the maker rate (lower) until the CFEE activity posts
        cash_tol += sum(abs(e["amount_usd"]) * (1 - CRYPTO_USD_FEE_MIN / CRYPTO_USD_FEE_EST) for e in st["fee_estimates"].values())
        if st["open"] and abs(bc - st["cash"]) > cash_tol:
            diffs.append({"cash_broker": round(bc, 4), "cash_ledger": round(st["cash"], 4)})
        self.recon = {"ok": not diffs, "diffs": diffs, "n_positions": len(bpos), "cash_tol": round(cash_tol, 4),
                      "open_fee_estimates": len(st["fee_estimates"]),
                      "unsynced_fills": sum(1 for r in (extra or ()) if r.get("record_type") == "fill")}
        return self.recon

    def mark(self, acct, sess):
        st = self.ledger.state()
        eq = _f(acct["equity"])
        peak = max(st["peak_equity"] or eq, eq)
        dd = risk.drawdown(eq, peak)
        m = {"record_type": "mark", "trading_date": sess["trading_date"], "equity": eq, "cash": _f(acct["cash"]),
             "long_market_value": _f(acct.get("long_market_value")), "peak_equity": peak, "drawdown": dd,
             "cum_modelled_cost": st["cum_modelled_cost"], "shadow_equity": eq - st["cum_modelled_cost"]}
        self.benchmark = benchmark.fetch_and_compute(self.data, st, eq, sess, self.now(),
                                                         last_equity=_f(acct.get("last_equity")) or None)    # D-119: in-memory SPY, returns only
        m["benchmark"] = benchmark.ledger_view(self.benchmark)
        self._rec(m)
        return m

    def kill(self, reason, flatten=False):
        self.log.append(f"KILL: {reason}")
        if not self.submit:
            return
        guard.trigger_kill(reason, self.kill_file)
        try:
            self.broker.cancel_all()
        except HTTPError as e:
            self.log.append(f"cancel_all failed: {e}")
        if flatten:
            for p in self.broker.positions():
                try:
                    self.broker.close_position(p["symbol"])
                except HTTPError as e:
                    self.log.append(f"close {p['symbol']} failed: {e}")
        if not self.ledger.state()["killed"]:
            self._rec({"record_type": "kill", "reason": reason, "flatten": flatten})

    # ---------------- planning ----------------
    def build_targets(self, brake):
        if self.protocol_id == "002":
            return self._build_targets_002(brake)
        return self._build_targets_001(brake)

    def _build_targets_001(self, brake):
        raw = signals.raw_targets(self.paper_ledger)
        eq_syms, cr_syms = [], []
        for r in raw:
            if r["asset"].startswith("BASKET:"):
                eq_syms += [m["symbol"] for m in (r["members"] or [])[: self.basket_n * 3]]
            else:
                s = signals.alpaca_symbol(r["asset"])
                (cr_syms if "/" in s else eq_syms).append(s)
        snaps = self.data.stock_snapshots(sorted(set(eq_syms + ["SPY"]))) if eq_syms else {}
        quotes = self.data.crypto_latest_quotes(sorted(set(cr_syms))) if cr_syms else {}
        refs = {s: reference_price(v) for s, v in snaps.items()}
        for s, q in quotes.items():
            if q.get("ap") and q.get("bp"):
                refs[s] = (float(q["ap"]), f"Alpaca crypto ask {q.get('t', '')[:19]}Z (bid {q['bp']})")
        info = {}
        # assets fetched lazily in rank order (basket stops at N chosen)
        for r in raw:
            syms = [m["symbol"] for m in (r["members"] or [])] if r["asset"].startswith("BASKET:") else [signals.alpaca_symbol(r["asset"])]
            chosen = 0
            for s in syms:
                try:
                    info[s] = self.broker.asset(s)
                except HTTPError:
                    info[s] = {}
                ok = info[s].get("tradable") and info[s].get("status") == "active" and (refs.get(s) or (None,))[0] and refs[s][0] >= signals.MIN_PX
                chosen += bool(ok)
                if r["asset"].startswith("BASKET:") and chosen >= self.basket_n:
                    break
        targets, notes = signals.expand(raw, info, refs, self.basket_n, brake)
        return targets, notes, refs, info, raw

    def _debate_path(self) -> Path:
        if self.debate_dir:
            return self.debate_dir
        return REPO / "debate" / self.now().astimezone(LISBON).date().isoformat()

    def _loss_streak_for_gate(self) -> int:
        streak = self.ledger.state().get("loss_streak") or 0
        need = self.L.loss_streak_postmortem
        if not need or streak < need:
            return streak
        path = self._debate_path() / "postmortem.md"
        if not path.is_file():
            self.log.append(f"postmortem required after {streak} consecutive losses")
            return streak
        text = path.read_text(errors="replace")
        if "POSTMORTEM" not in text or len(text.strip()) < 40:
            self.log.append("postmortem file is missing the POSTMORTEM marker")
            return streak
        try:
            rel = str(path.relative_to(REPO))
        except ValueError:
            rel = path.name
        self._rec({"record_type": "postmortem", "path": rel, "loss_streak": streak})
        return 0

    def _build_targets_002(self, brake):
        raw = [r for r in signals.raw_targets(self.paper_ledger) if str(r["asset"]).startswith("BASKET:")]
        for r in raw:
            r["weight"] = PROTO.BUYBACK_WEIGHT
            r["tier"] = "dev_supported"
        orders, err = PROTO.load_orders_intent(self._debate_path() / "orders_intent.json")
        if err:
            self.log.append(err)
        tactical = []
        for order in orders:
            sized, why = PROTO.size_tactical(order)
            if why:
                sym = order.get("symbol") if isinstance(order, dict) else "?"
                self.blocked.append({"symbol": sym, "reason": why})
                continue
            tactical.append(sized)
        eq_syms = ["SPY", "QQQ"]
        for r in raw:
            eq_syms += [m["symbol"] for m in (r["members"] or [])[: self.basket_n * 3]]
        eq_syms += [t["symbol"] for t in tactical]
        snaps = self.data.stock_snapshots(sorted(set(eq_syms))) if eq_syms else {}
        refs = {s: reference_price(v) for s, v in snaps.items()}
        info = {}
        for r in raw:
            chosen = 0
            for m in r["members"] or []:
                s = m["symbol"]
                try:
                    info[s] = self.broker.asset(s)
                except HTTPError:
                    info[s] = {}
                px = (refs.get(s) or (None,))[0]
                ok = info[s].get("tradable") and info[s].get("status") == "active" and px and px >= signals.MIN_PX
                chosen += bool(ok)
                if chosen >= self.basket_n:
                    break
        for s in ["SPY", "QQQ", *[t["symbol"] for t in tactical]]:
            if s in info:
                continue
            try:
                info[s] = self.broker.asset(s)
            except HTTPError:
                info[s] = {}
        targets, notes = signals.expand(raw, info, refs, self.basket_n, brake, caps=dict(self.L.caps))
        scale = 0.5 if brake else 1.0
        have = {t["symbol"] for t in targets}
        for sym, w in PROTO.CORE_WEIGHTS:
            px = (refs.get(sym) or (None,))[0]
            a = info.get(sym) or {}
            if not (a.get("tradable") and a.get("status") == "active" and px):
                self.blocked.append({"symbol": sym, "reason": "core sleeve: not tradable or no reference price"})
                continue
            targets.append({"symbol": sym, "tier": "core", "weight": w * scale, "thesis_id": "ALPACA-PAPER-002 core",
                            "signal_ref": {"protocol": "ALPACA-PAPER-002", "sleeve": "core"}})
            have.add(sym)
        for t in tactical:
            if t["symbol"] in have:
                self.blocked.append({"symbol": t["symbol"], "reason": "already in the core or buyback sleeve"})
                continue
            row = {**t, "weight": t["weight"] * scale}
            # Wire the live IEX ask into risk math so a thin dailyBar print cannot put a valid stop
            # above the book (9 Nov UUP: stop 29.04, dailyBar 29.025, ask 29.05).
            touch, touch_at, touch_note = quote_for_risk(snaps.get(t["symbol"]) or {}, "buy")
            if touch is not None:
                row["fresh_price"] = touch
                row["fresh_price_at"] = touch_at
                row["fresh_price_note"] = touch_note
            targets.append(row)
            have.add(t["symbol"])
        notes.append({"sleeve": "core", "weights": {s: w for s, w in PROTO.CORE_WEIGHTS}, "tactical_orders": len(tactical)})
        return targets, notes, refs, info, raw

    def run(self):
        guard.check_environment()
        lockp = REPO / "state" / "alpaca_cycle.lock"
        lockp.parent.mkdir(parents=True, exist_ok=True)
        with open(lockp, "w") as lk:
            try:
                fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise guard.BrokerGuardError("another alpaca cycle is running")
            return self._run()

    def _run(self):
        now = self.now()
        acct = self.broker.account()                       # asserts paper account
        clock = self.broker.clock()
        sess = session_info(clock, now)
        v = self.ledger.verify()
        if not v.ok:
            raise hashchain.IntegrityError(f"broker ledger broken at {v.first_broken_index}: {v.reason}")
        self._open_if_needed(acct)
        self._note_protocol()
        phase = resolve_phase(self.protocol_id, sess, self.session_phase)
        sess = {**sess, "phase": phase}
        self.phase = phase
        pending = self.sync_orders()
        st = self.ledger.state()
        killed = guard.kill_active(self.kill_file) or st["killed"]
        eq = _f(acct["equity"])
        peak = max(st["peak_equity"] or eq, eq)
        dd = risk.drawdown(eq, peak)
        out = {"session": sess, "mode": "submit" if self.submit else "dry-run", "equity": eq, "cash": _f(acct["cash"]), "dd": dd}
        if dd <= self.L.stop_dd:
            self.kill(f"auto-stop: drawdown {dd:.1%} <= {self.L.stop_dd:.0%}", flatten=True)
            killed = killed or "auto-stop -30%"
        if killed:
            self.log.append(f"kill switch active: {killed} -> no new orders; open orders cancelled")
            if self.submit:
                try:
                    self.broker.cancel_all()
                except HTTPError as e:
                    self.log.append(f"cancel_all failed: {e}")
        extra = [] if self.submit else pending
        rec = self.reconcile(acct, extra=extra)
        if not rec["ok"]:
            self.sleep(2)
            pending = self.sync_orders()
            extra = [] if self.submit else pending
            rec = self.reconcile(extra=extra)
            if not rec["ok"] and not killed:
                self.kill(f"reconciliation mismatch: {rec['diffs'][:5]}")
                killed = "reconciliation mismatch"
        done = any(c["trading_date"] == sess["trading_date"] and c["phase"] == sess["phase"] and c["mode"] == "submit"
                   and c["status"] == "complete" for c in st["cycles"])
        brake = dd <= self.L.brake_dd
        if not killed and not done:
            self._plan_and_submit(acct, sess, dd, brake)
        elif done:
            self.log.append(f"cycle {sess['trading_date']}/{sess['phase']} already complete -> only sync/reconcile/mark (idempotent)")
        if self.submit and self.results:
            self.sleep(3)
            self.sync_orders()
            acct = self.broker.account()
            self.reconcile(acct)
            if not self.recon["ok"]:
                self.sleep(3)
                self.sync_orders()
                self.reconcile()
                if not self.recon["ok"]:
                    self.kill(f"post-trade reconciliation mismatch: {self.recon['diffs'][:5]}")
        m = self.mark(acct, sess)
        self._rec({"record_type": "reconcile", **self.recon})
        n_sub = sum(1 for r in self.results if r["status"] not in ("rejected", "error"))
        pg = self.plan_guard
        pg_rec = ({"plan_sha256": (pg["plan"] or {}).get("sha256"), "plan_created_at_utc": (pg["plan"] or {}).get("created_at_utc"),
                   "load_error": pg["reason"], "refused": pg["refused"]} if pg else None)
        status = "killed" if killed else ("refused_unplanned" if pg and pg["refused"] else "complete")
        if not done:
            self._rec({"record_type": "cycle", "trading_date": sess["trading_date"], "phase": sess["phase"],
                       "mode": "submit" if self.submit else "dry-run", "n_planned": len(self.plan), "n_blocked": len(self.blocked),
                       "n_submitted": n_sub, "status": status, "log": self.log[-20:],
                       **({"plan_guard": pg_rec} if pg_rec else {})})
        if not self.submit and self.plan_dir and not done:
            reasons = ([f"kill: {killed}"] if killed else []) + ([] if (self.recon or {}).get("ok") else ["reconciliation not OK"])
            pp = plan_guard.save(self.plan_dir, trading_date=sess["trading_date"], phase=sess["phase"],
                                 protocol_id=self.protocol_id, plan=self.plan, clean=not reasons, reasons=reasons,
                                 now=self.now())
            out["plan_file"] = str(pp)
        out.update(mark=m, benchmark=self.benchmark, plan=self.plan, blocked=self.blocked, results=self.results, recon=self.recon, log=self.log, done_before=done,
                   killed=killed, brake=brake, timemachine=self.timemachine_notes,
                   close_stop_cancels=self.close_stop_cancels)
        if self.phase == "close" and self.debate_dir and (self.debate_dir / "00_pacote.json").is_file():
            from ..debate.fan_in import close_day
            out["dac_status"] = close_day(self.debate_dir, write=bool(self.submit))
        out["summary_md"] = summary_pt(self, out)
        if self.submit:
            self.summary_dir.mkdir(parents=True, exist_ok=True)
            p = self.summary_dir / f"{now.astimezone(LISBON):%Y-%m-%d}.md"
            with open(p, "a") as f:
                f.write(out["summary_md"] + "\n")
            out["summary_path"] = str(p)
        return out

    def _plan_and_submit(self, acct, sess, dd, brake):
        eq = _f(acct["equity"])
        if self.submit and self.plan_dir:
            body, why = plan_guard.load(self.plan_dir, trading_date=sess["trading_date"], phase=sess["phase"],
                                        protocol_id=self.protocol_id, now=self.now())
            self.plan_guard = {"plan": body, "reason": why, "refused": [], "used": {}}
            if why:
                self.log.append(f"D-169 plan guard: {why} -> no new orders this run")
        targets, notes, refs, info, raw = self.build_targets(brake)
        self.notes = notes
        bpos = {norm(p["symbol"]): p for p in self.broker.positions()}
        opn = self.broker.orders("open")
        tmap = {t["symbol"]: t for t in targets}
        for s in bpos:          # held but no longer a target -> target 0
            if not any(norm(t) == s for t in tmap):
                sym = bpos[s]["symbol"] if bpos[s].get("asset_class") != "crypto" else bpos[s]["symbol"].replace("USD", "/USD")
                tmap[sym] = {"symbol": sym, "tier": "exit", "weight": 0.0, "thesis_id": "exit: no longer in report v3", "signal_ref": None}
        st = self.ledger.state()
        bought_today = {norm(o["intent"]["symbol"]) for o in st["orders"].values()
                        if o["intent"]["trading_date"] == sess["trading_date"] and o["intent"]["side"] == "buy" and o["status"] != "rejected"}
        gross = sum(abs(_f(p.get("market_value"))) for p in bpos.values()) + sum(
            (_f(o.get("qty")) - _f(o.get("filled_qty"))) * _f(o.get("limit_price")) for o in opn if o["side"] == "buy")
        cash_free = _f(acct["cash"]) - sum((_f(o.get("qty")) - _f(o.get("filled_qty"))) * _f(o.get("limit_price")) for o in opn if o["side"] == "buy")
        orders_today = self.ledger.submits_on(sess["trading_date"]) if self.submit else 0
        turnover = self.ledger.notional_on(sess["trading_date"]) if self.submit else 0.0
        tier_w = {}
        for s, p in bpos.items():
            t = next((t for t in tmap.values() if norm(t["symbol"]) == s), None)
            if t:
                tier_w[t["tier"]] = tier_w.get(t["tier"], 0.0) + abs(_f(p.get("market_value"))) / eq
        if self.phase == "close":
            for t in tmap.values():
                if t.get("tier") == "tactical" or t.get("day_trade"):
                    t["weight"] = 0.0
                    t["session_close"] = True
            for o in st["orders"].values():
                intent = o["intent"]
                if intent.get("tier") == "tactical" and intent.get("side") == "buy":
                    sym = intent["symbol"]
                    if norm(sym) in bpos and not any(norm(x) == norm(sym) and tmap[x].get("tier") == "tactical" for x in tmap):
                        tmap[sym] = {"symbol": sym, "tier": "tactical", "weight": 0.0, "day_trade": True, "session_close": True,
                                     "thesis_id": intent.get("thesis_id"), "signal_ref": intent.get("signal_ref"),
                                     "stop_price": intent.get("stop_price")}
            # D-146: a resting protective stop is not an exit at close. Cancel it first so the full held qty is sold.
            flat = {norm(s) for s, t in tmap.items() if t.get("session_close")}
            opn, bpos = self._clear_close_stops(opn, bpos, flat)
        pend = {}
        for o in opn:
            k = norm(o["symbol"])
            q = _f(o.get("qty")) - _f(o.get("filled_qty"))
            pend.setdefault(k, {"buy": 0.0, "sell": 0.0})[o["side"]] += q
        allow = set(tmap)
        day_dd, week_dd = window_drawdowns(st, eq, sess["trading_date"])
        loss_streak = self._loss_streak_for_gate()
        intents = []
        for sym, t in tmap.items():
            k = norm(sym)
            ref, src = refs.get(sym) or (None, "none")
            a = info.get(sym) or {}
            crypto = "/" in sym
            if ref is None:
                bp = bpos.get(k)
                ref, src = (_f(bp.get("current_price")), "Alpaca position current_price") if bp else (None, "none")
            if not ref:
                self.blocked.append({"symbol": sym, "reason": "no reference price"})
                continue
            held = _f(bpos.get(k, {}).get("qty"))
            pb, ps = pend.get(k, {}).get("buy", 0.0), pend.get(k, {}).get("sell", 0.0)
            cur = held + pb - ps
            tgt_qty = t["weight"] * eq / ref
            delta = tgt_qty - cur
            tgt_val = tgt_qty * ref
            band = dollar_band(
                protocol_id=self.protocol_id, tier=t["tier"], target_weight=t["weight"],
                current_qty=cur, equity=eq, min_trade_usd=self.L.min_trade_usd,
                core_rebalance_band=getattr(self.L, "core_rebalance_band", 0.0) or 0.0,
                rebalance_band=self.L.rebalance_band, target_value=tgt_val)
            if should_skip_lot(target_weight=t["weight"], delta_qty=delta, ref_price=ref, band_usd=band):
                continue
            if t["weight"] == 0 and held - ps <= 1e-9:
                continue
            side = "buy" if delta > 0 else "sell"
            if side == "buy" and self.phase in ("midday", "close"):
                self.blocked.append({"symbol": sym, "reason": f"exit-only phase {self.phase}"})
                continue
            qty = abs(delta) if t["weight"] > 0 else held - ps
            tranche = False
            fractionable = a.get("fractionable", crypto)
            if crypto:
                qty = math.floor(qty * 1e8) / 1e8
                mn = _f(a.get("min_order_size"))
                if qty < mn:
                    self.blocked.append({"symbol": sym, "reason": f"below crypto min order size {mn}"})
                    continue
            elif not fractionable or (sess["phase"] == "pre_open" and False):
                qty = math.floor(qty + 1e-9)
            else:
                qty = math.floor(qty * 1e6) / 1e6
            if qty <= 0:
                self.blocked.append({"symbol": sym, "reason": "qty rounds to 0 (not fractionable)"})
                continue
            if crypto:
                q_ask = ref
                lim = round(q_ask * (1.002 if side == "buy" else 0.995), 2)
                tif = "gtc"
            else:
                lim = round_limit(ref * (1 + self.L.limit_band) if side == "buy" else ref * (1 - self.L.limit_band), side)
                tif = "day"
            if side == "buy" and self.protocol_id == "002" and t["tier"] in ("core", "dev_supported") and lim > 0:
                cap_qty = (self.L.max_order_frac * eq) / lim
                if qty > cap_qty + 1e-9:
                    qty = math.floor(cap_qty * 1e6) / 1e6
                    tranche = True
                    if qty <= 0:
                        self.blocked.append({"symbol": sym, "reason": "tranche rounds to 0"})
                        continue
            in_buffer = (not crypto and sess["is_open"] and (
                sess["mins_since_open"] < self.L.open_buffer_min or sess["mins_to_close"] < self.L.close_buffer_min))
            if in_buffer and not (self.phase == "close" and side == "sell"):
                self.blocked.append({"symbol": sym, "reason": "first/last 15 minutes of the session"})
                continue
            intent_row = {"symbol": sym, "side": side, "qty": qty, "limit_price": lim, "ref_price": ref, "ref_source": src, "tif": tif,
                            "tier": t["tier"], "weight_target": t["weight"], "thesis_id": t["thesis_id"], "rank": t.get("rank"),
                            "signal_ref": t["signal_ref"], "asset_class": "crypto" if crypto else "us_equity",
                            "fractionable": bool(fractionable), "held_qty": held, "pending_buy": pb, "pending_sell": ps,
                            "order_type": "limit", "stop_price": t.get("stop_price"), "session_close": bool(t.get("session_close")),
                            "tranche": tranche, "pre_debate_p": t.get("pre_debate_p"), "post_debate_p": t.get("post_debate_p"),
                            "sizing_p": t.get("sizing_p"), "anti_escalation": t.get("anti_escalation")}
            if t.get("fresh_price") is not None:
                intent_row["fresh_price"] = t["fresh_price"]
                intent_row["fresh_price_at"] = t.get("fresh_price_at")
                intent_row["fresh_price_note"] = t.get("fresh_price_note")
            intents.append(intent_row)
        if self.protocol_id == "002" and self.phase != "close":
            planned_sell = {norm(i["symbol"]) for i in intents if i["side"] == "sell"}
            open_sell = {norm(o["symbol"]) for o in opn if o["side"] == "sell"}
            for sym, t in tmap.items():
                if t.get("tier") != "tactical" or not t.get("stop_price") or t.get("weight", 0) <= 0:
                    continue
                k = norm(sym)
                held = _f(bpos.get(k, {}).get("qty"))
                if held <= 1e-9 or k in planned_sell or k in open_sell:
                    continue
                stop = float(t["stop_price"])
                lim = round_limit(stop * (1 - self.L.limit_band), "sell")
                ref, src = refs.get(sym) or (_f(bpos.get(k, {}).get("current_price")), "Alpaca position current_price")
                intents.append({"symbol": sym, "side": "sell", "qty": held, "limit_price": lim, "stop_price": stop,
                                "ref_price": ref or stop, "ref_source": src, "tif": "day", "tier": "tactical",
                                "weight_target": t.get("weight"), "thesis_id": t.get("thesis_id"), "rank": None,
                                "signal_ref": t.get("signal_ref"), "asset_class": "us_equity", "fractionable": True,
                                "held_qty": held, "pending_buy": 0.0, "pending_sell": 0.0, "order_type": "stop_limit",
                                "session_close": False, "tranche": False})
        intents.sort(key=lambda i: (i["side"] != "sell", i.get("rank") or 0))
        expl_now = tier_w.get("exploratory", 0.0)
        tactical_now = tier_w.get("tactical", 0.0)
        core_now = tier_w.get("core", 0.0)
        rejects = 0
        for seq, it in enumerate(intents):
            notional = it["qty"] * it["limit_price"]
            tier_after = (tier_w.get(it["tier"], 0.0) + notional / eq) if it["tier"] != "dev_supported" else (tier_w.get("dev_supported", 0.0) + notional / eq)
            per_pos_after = (_f(bpos.get(norm(it["symbol"]), {}).get("market_value")) + it["pending_buy"] * it["limit_price"] + notional) / eq
            buy = it["side"] == "buy"
            ctx = {"equity": eq, "cash_free": cash_free, "gross_committed": gross, "held_qty": it["held_qty"], "pending_sell_qty": it["pending_sell"],
                   "orders_today": orders_today, "turnover_today": turnover, "allow_list": allow, "dd": dd, "killed": None,
                   "bought_today": bought_today, "exploratory_after": expl_now + (notional / eq if it["tier"] == "exploratory" and buy else 0.0),
                   "tactical_after": tactical_now + (notional / eq if it["tier"] == "tactical" and buy else 0.0),
                   "core_after": core_now + (notional / eq if it["tier"] == "core" and buy else 0.0),
                   "day_dd": day_dd, "week_dd": week_dd, "loss_streak": loss_streak}
            o = {**it, "type": it.get("order_type") or "limit", "tier": it["tier"] if it["tier"] != "exit" else "exploratory",
                 "tier_weight_after": tier_after if it["tier"] == "dev_supported" else per_pos_after}
            now = self.now()
            viol = (risk.check_order(o, ctx, self.L, now=now) if it["tier"] != "exit" or it["side"] == "buy"
                    else risk.check_order({**o, "side": "sell"}, ctx, self.L, now=now))
            if viol:
                self.blocked.append({"symbol": it["symbol"], "side": it["side"], "qty": it["qty"], "reason": "; ".join(viol)})
                continue
            fp_body = {"symbol": it["symbol"], "side": it["side"], "qty": it["qty"], "limit_price": it["limit_price"],
                       "type": it.get("order_type") or "limit", "tif": it.get("tif")}
            if it.get("stop_price"):
                fp_body["stop_price"] = it["stop_price"]
            risk_fp = guard.order_fingerprint(fp_body)
            if not guard.pass_valid({"verdict": "PASS", "trading_date": sess["trading_date"], "fingerprint": risk_fp},
                                    fp_body, sess["trading_date"]):
                self.blocked.append({"symbol": it["symbol"], "side": it["side"], "qty": it["qty"],
                                     "reason": "risk pass does not match this order fingerprint"})
                continue
            intent = {"record_type": "intent", "portfolio_id": PORTFOLIO_ID, "trading_date": sess["trading_date"], "phase": sess["phase"],
                      "seq": seq, **it, "modelled_cost_bps": modelled_cost_bps(
                          it["symbol"], price=it.get("limit_price") or it.get("fresh_price"),
                          bid=it.get("bid"), ask=it.get("ask"), asset_class=it["asset_class"]),
                      "limits_version": "D-113" if self.protocol_id == "002" else "D-101"}
            intent["cid"] = cid_for(intent)
            intent["risk_fingerprint"] = risk_fp
            intent["risk_pass_date"] = sess["trading_date"]
            if self.plan_guard is not None:
                why = plan_guard.explain(it, self.plan_guard["plan"], self.plan_guard["used"])
                if why:
                    self.plan_guard["refused"].append({"symbol": it["symbol"], "side": it["side"], "qty": it["qty"],
                                                       "order_type": it.get("order_type") or "limit",
                                                       "notional": round(notional, 2), "reason": why})
                    self.blocked.append({"symbol": it["symbol"], "side": it["side"], "qty": it["qty"],
                                         "reason": f"D-169 plan guard: {why}"})
                    continue
            self.plan.append(intent)
            # running context
            if it["side"] == "buy":
                gross += notional; cash_free -= notional
                tier_w[it["tier"]] = tier_w.get(it["tier"], 0.0) + notional / eq
                if it["tier"] == "exploratory":
                    expl_now += notional / eq
                if it["tier"] == "tactical":
                    tactical_now += notional / eq
                if it["tier"] == "core":
                    core_now += notional / eq
                bought_today.add(norm(it["symbol"]))
                orders_today += 1
                turnover += notional
            if not self.submit:
                continue
            self._rec(intent)                                   # BEFORE submission (hash-chained)
            body_hash = hashlib.sha256(hashchain.canonical_json({k: intent[k] for k in ("symbol", "side", "qty", "limit_price", "tif", "cid")})).hexdigest()
            self._rec({"record_type": "submit", "cid": intent["cid"], "request_sha256": body_hash})
            try:
                if it.get("order_type") == "stop_limit":
                    r = self.broker.submit_stop_limit(it["symbol"], it["qty"], it["stop_price"], it["limit_price"], it["tif"], intent["cid"])
                else:
                    r = self.broker.submit_limit(it["symbol"], it["side"], it["qty"], it["limit_price"], it["tif"], intent["cid"])
                self._rec({"record_type": "ack", "cid": intent["cid"], "broker_order_id": r["id"], "status": r.get("status")})
                self.results.append({"symbol": it["symbol"], "side": it["side"], "qty": it["qty"], "limit": it["limit_price"], "tif": it["tif"],
                                     "status": r.get("status"), "id": r["id"], "cid": intent["cid"]})
            except HTTPError as e:
                rejects += 1
                self._rec({"record_type": "reject", "cid": intent["cid"], "http_status": e.status, "message": str(e.message)[:300]})
                self.results.append({"symbol": it["symbol"], "side": it["side"], "qty": it["qty"], "limit": it["limit_price"], "tif": it["tif"],
                                     "status": "rejected", "id": None, "cid": intent["cid"], "message": str(e.message)[:200]})
                if rejects >= 3:
                    self.kill(f">= 3 rejected orders in one run (last: {e.status} {str(e.message)[:120]})")
                    break
        self._note_timemachine()


    def _clear_close_stops(self, opn, bpos, flat):
        """Close phase (D-146): cancel open protective sell stops (stop / stop_limit / trailing_stop) on symbols that must
        flatten, confirm the cancel at the broker, and drop them from the open-order list so they are not counted as a
        pending sell. Dry-run cancels nothing and plans the flatten as if the cancel succeeded. A stop whose cancel is not
        confirmed stays counted (selling on top of it could oversell) and the symbol is reported as blocked."""
        stops = [o for o in opn if o.get("side") == "sell" and norm(o["symbol"]) in flat
                 and (o.get("type") or o.get("order_type")) in PROTECTIVE_TYPES]
        if not stops:
            return opn, bpos
        ids = {o["id"] for o in stops}
        if not self.submit:
            for o in stops:
                self.log.append(f"close: would cancel protective {o.get('type') or o.get('order_type')} {o['symbol']} "
                                f"({o['id']}) before flattening")
                self.close_stop_cancels.append({"symbol": o["symbol"], "id": o["id"], "status": "dry-run"})
            return [o for o in opn if o["id"] not in ids], bpos
        for o in stops:
            try:
                self.broker.cancel(o["id"])
            except HTTPError as e:                      # e.g. 422 already filled/canceled; the status poll decides
                self.log.append(f"close: cancel {o['symbol']} ({o['id']}) returned {e.status}: {str(e.message)[:120]}")
        status = {}
        waiting = set(ids)
        for attempt in range(CANCEL_CONFIRM_TRIES):
            for oid in sorted(waiting):
                try:
                    status[oid] = self.broker.order(oid).get("status")
                except HTTPError as e:
                    status[oid] = f"unknown ({e.status})"
            waiting = {oid for oid in waiting if status.get(oid) not in TERMINAL}
            if not waiting:
                break
            self.sleep(1)
        for o in stops:
            st = status.get(o["id"])
            self.close_stop_cancels.append({"symbol": o["symbol"], "id": o["id"], "status": st})
            if o["id"] in waiting:
                self.log.append(f"close: protective stop {o['symbol']} ({o['id']}) still {st}; flatten not submitted")
                self.blocked.append({"symbol": o["symbol"], "side": "sell",
                                     "reason": f"close flatten: protective stop cancel not confirmed (status {st})"})
            else:
                self.log.append(f"close: protective stop {o['symbol']} ({o['id']}) -> {st}")
        self.sync_orders()                              # writes order_end (or a late stop fill) before the flatten intent
        bpos = {norm(p["symbol"]): p for p in self.broker.positions()}   # a stop may have filled during the cancel
        return [o for o in opn if o["id"] not in ids or o["id"] in waiting], bpos

    def _note_timemachine(self):
        """Attach a tool verdict for each tactical buy. A missing pool degrades; it does not veto."""
        from . import timemachine as TM
        notes = []
        for intent in self.plan:
            if intent.get("tier") != "tactical" or intent.get("side") != "buy":
                continue
            loaded = TM.load_pool(sessions=self.bar_pool)
            if not loaded.get("ok"):
                notes.append({"symbol": intent["symbol"], "degraded": True, "reason": loaded.get("reason"),
                              "verdict_lines": []})
                continue
            target = intent.get("target_price")
            entry_time = intent.get("entry_time")
            if not intent.get("stop_price") or not target or not entry_time:
                notes.append({"symbol": intent["symbol"], "degraded": True, "verdict_lines": [],
                              "reason": "intent has no stop, target and entry_time; Time Machine not run"})
                continue
            doc = TM.run(intent["symbol"], intent["limit_price"], float(intent["stop_price"]), float(target),
                         entry_time, loaded["sessions"])
            notes.append({"symbol": intent["symbol"], "degraded": bool(doc.get("degraded")),
                          "reason": doc.get("reason"), "verdict_lines": list(doc.get("verdict_lines") or []),
                          "seed": doc.get("seed")})
        self.timemachine_notes = notes


def eur(x):
    return f"{x:,.2f}".replace(",", " ")


def _pct(x):
    return f"{x * 100:+.2f}%".replace("-", "−")


def benchmark_lines_pt(b: dict | None) -> list[str]:
    """D-119 report line: account vs SPY over the windows documented in agent/broker/benchmark.py."""
    if not b:
        return ["- **vs SPY:** indisponível (sem cálculo nesta execução)."]
    parts = []
    for key, label in (("since_start", "desde o início"), ("since_prior_close", "desde o fecho anterior")):
        w = b.get(key)
        if w:
            d = datetime.fromisoformat(w["base_date"])
            parts.append(f"{label} (base {d:%d/%m}): conta {_pct(w['account_return'])} · SPY {_pct(w['spy_return'])} · "
                         f"diferença {w['excess_pp']:+.2f} pp".replace("-", "−"))
    if not parts:
        return [f"- **vs SPY:** indisponível ({'; '.join(b.get('gaps') or ['sem dados'])[:200]})."]
    return [f"- **vs SPY:** " + "; ".join(parts) + f". Fonte: Alpaca IEX, retorno de preço sem dividendos ({b.get('spy_asof') or 'n/d'})."]


def summary_pt(c: Cycle, out: dict) -> str:
    now = datetime.now(timezone.utc).astimezone(LISBON)
    m = out["mark"]
    s = out["session"]
    L = [f"## Conta demo Alpaca (dinheiro fictício) — {now:%d/%m/%Y %H:%M} (Lisboa) · modo {out['mode']} · protocolo {c.protocol_id} · fase {s.get('phase')}", ""]
    L.append(f"- **Património:** {eur(m['equity'])} USD · liquidez {eur(m['cash'])} USD · investido {eur(m['long_market_value'])} USD · "
             f"queda desde o máximo {m['drawdown']:.1%} · património 'sombra' após custos estimados {eur(m['shadow_equity'])} USD.")
    L.extend(benchmark_lines_pt(out.get("benchmark")))
    L.append(f"- **Sessão:** {'mercado aberto' if s['is_open'] else 'mercado fechado; ordens de ações ficam para a abertura de ' + s['trading_date']}.")
    if out.get("killed"):
        L.append(f"- 🛑 **Travão de emergência ativo:** {out['killed']}. Nenhuma ordem nova até reveres.")
    elif out.get("brake"):
        L.append("- ⚠️ **Travão −20% ativo:** posições-alvo a metade e sem compras novas.")
    if out.get("done_before"):
        L.append("- Rebalanceamento de hoje já feito antes; esta execução só confirmou ordens, execuções e saldos.")
    res = out["results"] or [{"symbol": p["symbol"], "side": p["side"], "qty": p["qty"], "limit": p["limit_price"], "tif": p["tif"],
                              "status": "planeada (dry-run)", "id": None} for p in out["plan"]]
    if res:
        def _ord(r):
            stop = r.get("stop_price") or (next((p.get("stop_price") for p in out["plan"]
                   if p["symbol"] == r["symbol"] and p["side"] == r["side"]), None) if out.get("plan") else None)
            base = f"{r['side']} {r['qty']:g} {r['symbol']} lim {r['limit']:g}"
            if stop:
                base += f" stop {stop:g}"
            return f"{base} ({r['status']})"
        L.append(f"- **Ordens ({len(res)}):** " + "; ".join(_ord(r) for r in res[:40]))
    else:
        L.append("- **Ordens:** nenhuma (carteira já dentro das bandas).")
    if out.get("close_stop_cancels"):
        L.append("- **Stops protetores cancelados antes do fecho:** " + "; ".join(
            f"{c['symbol']} ({c['status']})" for c in out["close_stop_cancels"][:10]))
    if out["blocked"]:
        L.append(f"- **Bloqueadas pelas regras ({len(out['blocked'])}):** " + "; ".join(f"{b['symbol']}: {b['reason']}" for b in out["blocked"][:10]))
    r = out["recon"] or {}
    if r.get("ok") and r.get("unsynced_fills"):
        L.append(f"- **Reconciliação:** OK ({r['unsynced_fills']} execuções ainda não escritas no livro; o dry-run não grava — "
                 f"o próximo --submit grava-as). ({r.get('n_positions', 0)} posições).")
    else:
        L.append(f"- **Reconciliação:** {'OK' if r.get('ok') else 'DIFERENÇAS ' + str(r.get('diffs'))[:300]} ({r.get('n_positions', 0)} posições).")
    L.append("- Lembrete: a conta demo não simula derrapagem nem dividendos; o resultado real seria pior. Não é prova de vantagem.")
    return "\n".join(L)
