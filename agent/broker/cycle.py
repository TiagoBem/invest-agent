"""One idempotent rebalance cycle for ALPACA-PAPER-001 (D-101). Used by scripts/alpaca_daily_cycle.py.

Order of operations: guards -> account (paper assertion) -> sync fills of our orders -> kill / drawdown checks ->
reconcile -> plan from report-v3 targets -> pre-trade risk gate -> ledger intent (BEFORE submit) -> submit ->
re-sync -> reconcile -> mark -> cycle record -> pt-PT summary.
Dry-run (default for safety unless --submit): talks to the paper API read-only, writes NOTHING (no ledger, no file)."""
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
from . import guard, risk, signals
from .alpaca_paper import AlpacaPaper, round_limit
from .http import HTTPError
from .ledger import BrokerLedger, PORTFOLIO_ID, cid_for, norm
from .market_data import AlpacaData, reference_price

NY = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[2]
PROTOCOL = REPO / "docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md"
SUMMARY_DIR = REPO / "reports/alpaca_paper"
TERMINAL = {"filled", "canceled", "expired", "rejected", "done_for_day", "replaced", "stopped", "suspended"}
COST_BPS = {"us_equity": 10.0, "crypto": 15.0}     # shadow cost model: 5 bp fee/impact + half-spread (D-100 §1)
CRYPTO_QTY_TOL = 0.005                              # crypto fees may be taken in the received coin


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


class Cycle:
    def __init__(self, broker=None, data=None, ledger: BrokerLedger | None = None, paper_ledger=None, submit=False,
                 kill_file: Path | None = None, summary_dir: Path | None = None, now=None, sleep=time.sleep, limits=risk.LIMITS,
                 basket_n=signals.BASKET_N):
        self.broker = broker or AlpacaPaper()
        self.data = data or AlpacaData(self.broker.creds)
        self.ledger = ledger or BrokerLedger()
        self.paper_ledger = paper_ledger
        self.submit = submit
        self.kill_file = kill_file or guard.KILL_FILE
        self.summary_dir = Path(summary_dir or SUMMARY_DIR)
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.sleep, self.L, self.basket_n = sleep, limits, basket_n
        self.log, self.plan, self.blocked, self.results, self.recon = [], [], [], [], None

    # ---------------- helpers ----------------
    def _rec(self, rec):
        if self.submit:
            return self.ledger.append(rec)
        return None

    def _open_if_needed(self, acct):
        if self.ledger.state()["open"]:
            return
        proto = hashlib.sha256(PROTOCOL.read_bytes()).hexdigest() if PROTOCOL.exists() else None
        self._rec({"record_type": "open", "start_cash": _f(acct["cash"]), "start_equity": _f(acct["equity"]),
                   "account_id_sha256": hashlib.sha256(acct["account_number"].encode()).hexdigest(),
                   "account_currency": acct.get("currency"), "alpaca_multiplier": acct.get("multiplier"),
                   "rules": {**self.L.as_dict(), "decisions": ["D-093", "D-096", "D-100", "D-101", "D-103"], "long_only": True,
                             "order_type": "limit only", "basket_n": self.basket_n},
                   "benchmark": {"id": "SPY", "note": "SPY price return from Alpaca IEX (in-memory) vs equity"},
                   "protocol": {"path": str(PROTOCOL.relative_to(REPO)), "sha256": proto}})

    def sync_orders(self):
        """Record fill deltas / terminal states for every ledger order that has a broker id and is not terminal."""
        st = self.ledger.state()
        n = 0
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
                self._rec({"record_type": "fill", "cid": cid, "broker_order_id": o["broker_order_id"], "symbol": o["intent"]["symbol"],
                           "side": o["intent"]["side"], "qty": dq, "price": px, "broker_filled_at": b.get("filled_at"),
                           "modelled_cost_usd": dq * px * COST_BPS.get(ac, 10.0) / 1e4})
                n += 1
            if b.get("status") in TERMINAL:
                self._rec({"record_type": "order_end", "cid": cid, "status": b["status"], "broker_status_at": b.get("updated_at")})
            elif b.get("status") != o["status"] and self.submit:
                self._rec({"record_type": "ack", "cid": cid, "broker_order_id": o["broker_order_id"], "status": b.get("status")})
        return n

    def reconcile(self, acct=None):
        acct = acct or self.broker.account()
        st = self.ledger.state()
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
        if st["open"] and abs(bc - st["cash"]) > cash_tol:
            diffs.append({"cash_broker": round(bc, 4), "cash_ledger": round(st["cash"], 4)})
        self.recon = {"ok": not diffs, "diffs": diffs, "n_positions": len(bpos)}
        return self.recon

    def mark(self, acct, sess):
        st = self.ledger.state()
        eq = _f(acct["equity"])
        peak = max(st["peak_equity"] or eq, eq)
        dd = risk.drawdown(eq, peak)
        m = {"record_type": "mark", "trading_date": sess["trading_date"], "equity": eq, "cash": _f(acct["cash"]),
             "long_market_value": _f(acct.get("long_market_value")), "peak_equity": peak, "drawdown": dd,
             "cum_modelled_cost": st["cum_modelled_cost"], "shadow_equity": eq - st["cum_modelled_cost"]}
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
        self.sync_orders()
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
        rec = self.reconcile(acct)
        if not rec["ok"]:
            self.sleep(2)
            self.sync_orders()
            rec = self.reconcile()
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
        if not done:
            self._rec({"record_type": "cycle", "trading_date": sess["trading_date"], "phase": sess["phase"],
                       "mode": "submit" if self.submit else "dry-run", "n_planned": len(self.plan), "n_blocked": len(self.blocked),
                       "n_submitted": n_sub, "status": "complete" if not killed else "killed", "log": self.log[-20:]})
        out.update(mark=m, plan=self.plan, blocked=self.blocked, results=self.results, recon=self.recon, log=self.log, done_before=done,
                   killed=killed, brake=brake)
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
        targets, notes, refs, info, raw = self.build_targets(brake)
        self.notes = notes
        bpos = {norm(p["symbol"]): p for p in self.broker.positions()}
        opn = self.broker.orders("open")
        pend = {}
        for o in opn:
            k = norm(o["symbol"])
            q = _f(o.get("qty")) - _f(o.get("filled_qty"))
            pend.setdefault(k, {"buy": 0.0, "sell": 0.0})[o["side"]] += q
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
        allow = set(tmap)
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
            if t["weight"] > 0 and abs(delta) * ref < max(self.L.min_trade_usd, self.L.rebalance_band * tgt_val):
                continue
            if t["weight"] == 0 and held - ps <= 1e-9:
                continue
            side = "buy" if delta > 0 else "sell"
            qty = abs(delta) if t["weight"] > 0 else held - ps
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
            if not crypto and sess["is_open"] and (sess["mins_since_open"] < self.L.open_buffer_min or sess["mins_to_close"] < self.L.close_buffer_min):
                self.blocked.append({"symbol": sym, "reason": "first/last 15 minutes of the session"})
                continue
            intents.append({"symbol": sym, "side": side, "qty": qty, "limit_price": lim, "ref_price": ref, "ref_source": src, "tif": tif,
                            "tier": t["tier"], "weight_target": t["weight"], "thesis_id": t["thesis_id"], "rank": t.get("rank"),
                            "signal_ref": t["signal_ref"], "asset_class": "crypto" if crypto else "us_equity",
                            "fractionable": bool(fractionable), "held_qty": held, "pending_buy": pb, "pending_sell": ps})
        intents.sort(key=lambda i: (i["side"] != "sell", i.get("rank") or 0))
        expl_now = tier_w.get("exploratory", 0.0)
        rejects = 0
        for seq, it in enumerate(intents):
            notional = it["qty"] * it["limit_price"]
            tier_after = (tier_w.get(it["tier"], 0.0) + notional / eq) if it["tier"] != "dev_supported" else (tier_w.get("dev_supported", 0.0) + notional / eq)
            per_pos_after = (_f(bpos.get(norm(it["symbol"]), {}).get("market_value")) + it["pending_buy"] * it["limit_price"] + notional) / eq
            ctx = {"equity": eq, "cash_free": cash_free, "gross_committed": gross, "held_qty": it["held_qty"], "pending_sell_qty": it["pending_sell"],
                   "orders_today": orders_today, "turnover_today": turnover, "allow_list": allow, "dd": dd, "killed": None,
                   "bought_today": bought_today, "exploratory_after": expl_now + (notional / eq if it["tier"] == "exploratory" else 0.0)}
            o = {**it, "type": "limit", "tier": it["tier"] if it["tier"] != "exit" else "exploratory",
                 "tier_weight_after": tier_after if it["tier"] == "dev_supported" else per_pos_after}
            viol = risk.check_order(o, ctx, self.L) if it["tier"] != "exit" or it["side"] == "buy" else risk.check_order({**o, "side": "sell"}, ctx, self.L)
            if viol:
                self.blocked.append({"symbol": it["symbol"], "side": it["side"], "qty": it["qty"], "reason": "; ".join(viol)})
                continue
            intent = {"record_type": "intent", "portfolio_id": PORTFOLIO_ID, "trading_date": sess["trading_date"], "phase": sess["phase"],
                      "seq": seq, **it, "modelled_cost_bps": COST_BPS[it["asset_class"]], "limits_version": "D-101"}
            intent["cid"] = cid_for(intent)
            self.plan.append(intent)
            # running context
            if it["side"] == "buy":
                gross += notional; cash_free -= notional
                tier_w[it["tier"]] = tier_w.get(it["tier"], 0.0) + notional / eq
                if it["tier"] == "exploratory":
                    expl_now += notional / eq
                bought_today.add(norm(it["symbol"]))
            orders_today += 1
            turnover += notional
            if not self.submit:
                continue
            self._rec(intent)                                   # BEFORE submission (hash-chained)
            body_hash = hashlib.sha256(hashchain.canonical_json({k: intent[k] for k in ("symbol", "side", "qty", "limit_price", "tif", "cid")})).hexdigest()
            self._rec({"record_type": "submit", "cid": intent["cid"], "request_sha256": body_hash})
            try:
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


def eur(x):
    return f"{x:,.2f}".replace(",", " ")


def summary_pt(c: Cycle, out: dict) -> str:
    now = datetime.now(timezone.utc).astimezone(LISBON)
    m = out["mark"]
    L = [f"## Conta demo Alpaca (dinheiro fictício) — {now:%d/%m/%Y %H:%M} (Lisboa) · modo {out['mode']}", ""]
    L.append(f"- **Património:** {eur(m['equity'])} USD · liquidez {eur(m['cash'])} USD · investido {eur(m['long_market_value'])} USD · "
             f"queda desde o máximo {m['drawdown']:.1%} · património 'sombra' após custos estimados {eur(m['shadow_equity'])} USD.")
    s = out["session"]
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
        L.append(f"- **Ordens ({len(res)}):** " + "; ".join(f"{r['side']} {r['qty']:g} {r['symbol']} lim {r['limit']:g} ({r['status']})" for r in res[:40]))
    else:
        L.append("- **Ordens:** nenhuma (carteira já dentro das bandas).")
    if out["blocked"]:
        L.append(f"- **Bloqueadas pelas regras ({len(out['blocked'])}):** " + "; ".join(f"{b['symbol']}: {b['reason']}" for b in out["blocked"][:10]))
    r = out["recon"] or {}
    L.append(f"- **Reconciliação:** {'OK' if r.get('ok') else 'DIFERENÇAS ' + str(r.get('diffs'))[:300]} ({r.get('n_positions', 0)} posições).")
    L.append("- Lembrete: a conta demo não simula derrapagem nem dividendos; o resultado real seria pior. Não é prova de vantagem.")
    return "\n".join(L)
