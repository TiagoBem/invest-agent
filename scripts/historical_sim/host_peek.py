"""Host responder helper: show the oldest unanswered request compactly (+ last scored outcomes)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

Q = Path(sys.argv[1] if len(sys.argv) > 1 else "studies/historical_sim/advanced_lived/host_queue")
OUT = Q.parent


def main():
    pend = [p for p in sorted((Q / "requests").glob("*.json"), key=lambda p: p.stat().st_mtime)
            if not (Q / "responses" / p.name).exists()]
    if not pend:
        print("NONE")
        return
    r = json.loads(pend[0].read_text())
    pk, dr = r["packet"], r["rule_draft"]
    print(f"ID {r['request_id']} day {pk['day']} cpi_yoy={pk['cpi_yoy']} dcpi3m={pk['cpi_yoy_delta_3m']} "
          f"d10y63={pk['ust10y_delta_63']} dd={pk['drawdown']:.4f}")
    for s, t in pk["series"].items():
        tl = t["tail"]
        print(f" {s} last={t.get('last')} obs={t.get('last_obs')} pred={t['predict']} sc={t['scoreable']} "
              f"t8={[round(x, 4) for x in tl[-8:]]}" + (f" mom12={t.get('mom12'):.3f}" if t.get('mom12') is not None else ""))
    for s, t in dr["targets"].items():
        rl = {k: round(v["p"], 3) for k, v in t["roles"].items()}
        print(f" DRAFT {s}: pre={t['m0_before']:.3f} post={t['m0_after']:.3f} w={t['weight']:.4f} roles={rl}")
    try:
        st = json.loads((OUT / "state.json").read_text())
        a = st["agg"]
        bs = {s: (n, round(a['brier_pre'][s] / n, 4), round(a['brier_post'][s] / n, 4)) for s, n in a["scored"].items()}
        print(f" STATE nav={st['nav']:.5f} scored(n,pre,post)={bs} helped={a['helped']} hurt={a['hurt']}")
        print(" HIT", " ".join(f"{k}={v['hits']}/{v['n']},l20={sum(v['recent'][-20:])}" for k, v in st["stats"].items()))
    except Exception as e:  # noqa
        print(" STATE n/a", e)
    print(f" PENDING {len(pend)}")


if __name__ == "__main__":
    main()
