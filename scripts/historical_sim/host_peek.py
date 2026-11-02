"""Host responder helper: show the oldest unanswered request compactly (+ last scored outcomes).

D-141: requests from an older prompt_version or for a day already checkpointed in state.json are stale
(e.g. the v1 request for 2005-09-01 written just before the quota pause). They are skipped and counted, not
deleted. Packet v2 context, events and coverage print on two compact lines. ``--rules`` prints the standing
rules file once per host session.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
Q = Path(ARGS[0] if ARGS else "studies/historical_sim/advanced_lived/host_queue")
OUT = Q.parent


def _current_prompt() -> str:
    try:
        from scripts.historical_sim.advanced import PROMPT_VERSION
    except ImportError:  # pragma: no cover - run from another cwd
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from scripts.historical_sim.advanced import PROMPT_VERSION  # type: ignore
    return PROMPT_VERSION


def bt_line(pk: dict, st: dict | None) -> str | None:
    """D-143: one compact line of the cumulative counterfactual table (demonstrated verdicts only)."""
    blk, src = pk.get("backtest_so_far"), "packet, cite bt:cumulative"
    if not blk and st and (st.get("agg") or {}).get("backtest"):
        try:
            from scripts.historical_sim.backtest import packet_block
        except ImportError:  # pragma: no cover
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
            from scripts.historical_sim.backtest import packet_block  # type: ignore
        blk, src = packet_block(st["agg"]["backtest"], st.get("last_day")), "state, not citable"
    if not blk:
        return None
    a = blk["actual"]
    shown, quiet = [], 0
    for name, r in sorted(blk["vs_actual"].items()):
        tags = [f"brier {r['brier']} t={r['t_brier']}"] if r["brier"] in ("better", "worse") else []
        tags += [f"pnl {r['pnl']} t={r['t_pnl']}"] if r["pnl"] in ("better", "worse") else []
        if tags:
            shown.append(f"{name}(n={r['n']}): " + ", ".join(tags))
        else:
            quiet += 1
    return (f" BT [{src}] through {blk['through']} ACTUAL n={a['n']} brier={a['brier']} pnl={a['pnl_sum']:+.5f} | "
            + ("; ".join(shown) or "no alternative demonstrated") + f" | not_demonstrated={quiet}")


def bt_hist_line(day: str) -> str | None:
    """D-143: the offline recompute (backtest/summary.json) over all lived outcomes, shown only when every outcome
    in it settled before this request's day (point-in-time). Demonstrated verdicts only; not citable."""
    try:
        doc = json.loads((OUT / "backtest" / "summary.json").read_text())
    except (OSError, ValueError):
        return None
    if not doc.get("last_settle") or doc["last_settle"] >= day:
        return None
    rows = (doc.get("summary") or {}).get("ALL") or {}
    act = rows.get("ACTUAL")
    if not act:
        return None
    shown = [f"{k}(n={r['n']}): " + ", ".join(
                ([f"brier {r['brier_verdict']} t={r['t_brier']}"] if r["brier_verdict"] in ("better", "worse") else [])
                + ([f"pnl {r['pnl_verdict']} t={r['t_pnl']}"] if r["pnl_verdict"] in ("better", "worse") else []))
             for k, r in sorted(rows.items())
             if k != "ACTUAL" and ("better" in (r["brier_verdict"], r["pnl_verdict"])
                                   or "worse" in (r["brier_verdict"], r["pnl_verdict"]))]
    return (f" BT-HIST [offline, not citable] {doc.get('first_settle')}..{doc['last_settle']} ACTUAL n={act['n']} "
            f"brier={act['brier']} pnl={act['pnl_sum']:+.5f} | " + ("; ".join(shown) or "no alternative demonstrated"))


def pending(q: Path, last_day: str | None, prompt_version: str) -> tuple[list[tuple[Path, dict]], int]:
    live, stale = [], 0
    for p in sorted((q / "requests").glob("*.json"), key=lambda p: p.stat().st_mtime):
        if (q / "responses" / p.name).exists():
            continue
        try:
            r = json.loads(p.read_text())
        except ValueError:  # the runner is still writing this request; it shows on the next peek
            continue
        day = (r.get("packet") or {}).get("day") or ""
        if r.get("prompt_version") != prompt_version or (last_day and day <= last_day):
            stale += 1
            continue
        live.append((p, r))
    return live, stale


def _ctx_line(pk: dict) -> str:
    c = pk.get("context") or {}
    parts = []
    cv = c.get("curve")
    if cv:
        parts.append(f"curve[{cv['id']}] 3m={cv.get('ust3m')} 2y={cv.get('ust2y')} 10y={cv.get('ust10y')} "
                     f"30y={cv.get('ust30y')} 2s10s={cv.get('s2s10s_bp')}bp d63={cv.get('s2s10s_chg63_bp')}")
    fx = c.get("fx_cross")
    if fx:
        parts.append(f"fx[{fx['id']}] " + " ".join(f"{k}={fx[k]['last']}({fx[k]['chg20_pct']}%20d)"
                                                  for k in ("usdjpy", "gbpusd", "usdchf") if k in fx))
    po = c.get("policy")
    if po:
        lc = po.get("last_change") or {}
        parts.append(f"policy[{po['id']}] effr={po['effr']} tgt={po['target_lo']}-{po['target_hi']} "
                     f"last={lc.get('dir')}{lc.get('bp')}bp@{lc.get('obs')} 12m={po['changes_12m']}")
    ps = c.get("positioning")
    if ps:
        parts.append(f"cot[{ps['id']}] " + " ".join(f"{k}:lev{v['lev_pct_oi']}z{v['lev_z52']}"
                                                   for k, v in ps["contracts"].items()))
    nw = c.get("news")
    if nw:
        parts.append(f"news[{nw['id']}] tone={nw['avg_tone']} conflict={nw['conflict_share']} n7d={nw['events_7d']}")
    return " | ".join(parts) or "no v2 context"


def main():
    try:
        st = json.loads((OUT / "state.json").read_text())
    except Exception:  # noqa
        st = None
    if "--rules" in sys.argv:
        f = Q / "STANDING_RULES.md"
        print(f.read_text() if f.exists() else "NO STANDING_RULES.md (the runner writes it on start)")
    live, stale = pending(Q, (st or {}).get("last_day"), _current_prompt())
    if not live:
        print(f"NONE stale_skipped={stale}")
        return
    p, r = live[0]
    pk, dr = r["packet"], r["rule_draft"]
    print(f"ID {r['request_id']} day {pk['day']} pv={r.get('prompt_version')} cpi_yoy={pk['cpi_yoy']} "
          f"dcpi3m={pk['cpi_yoy_delta_3m']} d10y63={pk['ust10y_delta_63']} dd={pk['drawdown']:.4f}")
    for s, t in pk["series"].items():
        tl = t["tail"]
        print(f" {s} last={t.get('last')} obs={t.get('last_obs')} pred={t['predict']} sc={t['scoreable']} "
              f"t8={[round(x, 4) for x in tl[-8:]]}" + (f" mom12={t.get('mom12'):.3f}" if t.get('mom12') is not None else ""))
    if pk.get("packet_version", 1) >= 2:
        print(" CTX " + _ctx_line(pk))
        print(" EVT " + (", ".join(e["id"] for e in pk.get("events_today") or []) or "none")
              + " | GAPS " + (",".join(pk.get("gaps") or []) or "none"))
    for s, t in dr["targets"].items():
        rl = {k: round(v["p"], 3) for k, v in t["roles"].items()}
        print(f" DRAFT {s}: pre={t['m0_before']:.3f} post={t['m0_after']:.3f} w={t['weight']:.4f} roles={rl}")
    if st:
        a = st["agg"]
        bs = {s: (n, round(a['brier_pre'][s] / n, 4), round(a['brier_post'][s] / n, 4)) for s, n in a["scored"].items()}
        print(f" STATE nav={st['nav']:.5f} scored(n,pre,post)={bs} helped={a['helped']} hurt={a['hurt']} "
              f"fan_in={a.get('fan_in', {})}")
        print(" HIT", " ".join(f"{k}={v['hits']}/{v['n']},l20={sum(v['recent'][-20:])}" for k, v in st["stats"].items()))
    bl = bt_line(pk, st)
    if bl:
        print(bl)
    bh = bt_hist_line(pk["day"])
    if bh:
        print(bh)
    print(f" PENDING {len(live)} stale_skipped={stale}")


if __name__ == "__main__":
    main()
