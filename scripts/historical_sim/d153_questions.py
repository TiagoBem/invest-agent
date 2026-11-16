"""D-153 model-only questions on licence-checked free PIT data (see prepare_d153.py for sources and terms).

All rows follow the brier_levers contract: one row per made-day with features from data dated <= made only,
`settle` = the observation that reveals the label, y None on the open tail. Each question is scored alone by BSS vs
its expanding PIT climatology; promotion (p_use = model) needs the running verdict `better` (HAC |t| >= 2, n >= 30,
and so BSS > 0). Hyper-parameters are fixed in advance, nothing is tuned on evaluated outcomes.

  ust2y_* / us2s10s_* / usdjpy_*   dir_5d, dir_20d, vol_5d, band80 on the 2y CMT, the 10y-2y spread (Treasury par
                                   curve, public domain) and USD/JPY (ECB crosses); vol clustering is the known edge
  effr_move_5d                     EFFR minus the target-range floor changes by >= 1 bp over the next 5 obs
                                   (NY Fed EFFR); features: month-end / quarter-end and scheduled FOMC decision in the
                                   next 5 weekdays (published calendars), recent share of moving 5-obs windows, spread
                                   distance from its 60-obs median
  cpi_mm_accel_cle                 next CPI m/m (SA) print above the previous print; feature: Cleveland Fed nowcast
                                   on the eve of the release minus the previous print
  cpicore_mm_accel_cle             same for core CPI
  cpi_mm_above_nowcast             CPI m/m print above the Cleveland nowcast of the eve (surprise sign; expected to
                                   have no edge, kept so the null is measured, not assumed)
  <s>_vol_5d_cpi                   5-day vol question with a CPI release (Cleveland-marked release days, 2013-09+) in
                                   the next 5 weekdays as a group; rows only from the first known release
  ust10y_dir_20d_ins               10y direction 20 obs with SEC Form 4 open-market purchase breadth (distinct issuers,
                                   5-day sum, z vs trailing 250 filing days) as an extra feature (research)
"""
from __future__ import annotations

import bisect
import math


def _bl():
    from . import brier_levers as bl
    return bl


def _clipz(z: float) -> float:
    return max(-4.0, min(4.0, z))


def spread(a: list[tuple[str, float]], b: list[tuple[str, float]]) -> list[tuple[str, float]]:
    bd = dict(b)
    return [(o, v - bd[o]) for o, v in a if o in bd]


def effr_questions(effr, lo, fomc, open_tail: bool = False, h: int = 5) -> list[dict]:
    bl = _bl()
    ld = dict(lo)
    pts = [(o, v - ld[o]) for o, v in effr if o in ld]
    obs = [o for o, _ in pts]
    s = [v for _, v in pts]
    rows = []
    for t in range(70, len(s) if open_tail else len(s) - h):
        hi = bl.add_weekdays(obs[t], h)
        me = int(obs[t][:7] != hi[:7])
        qe = int(me and hi[5:7] in ("01", "04", "07", "10"))
        f5 = bl.fomc_in_window(fomc, obs[t], h, include_made=False) if fomc else 0
        moves = sum(1 for k in range(t - 60, t - h + 1) if abs(s[k + h] - s[k]) > 0.005) / (61 - h)
        med = sorted(s[t - 60:t + 1])[30]
        x = [float(me), float(qe), float(f5), moves * 4 - 2, _clipz(abs(s[t] - med) * 20)]
        done = t + h < len(s)
        rows.append({"made": obs[t], "settle": obs[t + h] if done else None, "x": x,
                     "y": (1 if abs(s[t + h] - s[t]) > 0.005 else 0) if done else None})
    return rows


def cle_questions(cle: list[dict], open_tail: bool = False) -> dict[str, list[dict]]:
    out = {"cpi_mm_accel_cle": [], "cpicore_mm_accel_cle": [], "cpi_mm_above_nowcast": []}
    rows = [r for r in cle if r.get("nowcast_cpi")]
    for i in range(1, len(rows)):
        r, p = rows[i], rows[i - 1]
        if p.get("actual_cpi") is None or not p.get("release"):
            continue
        rel = r.get("release")
        if not rel and (not open_tail or any(x.get("release") for x in rows[i + 1:])):
            continue  # never released (e.g. Oct 2025, cancelled in the shutdown) or not open
        nc = [x for x in r["nowcast_cpi"] if x[0] > p["release"] and (not rel or x[0] < rel)]
        nk = dict(x for x in r.get("nowcast_core") or [] if x[0] > p["release"] and (not rel or x[0] < rel))
        if not nc:
            continue
        made, n = nc[-1]
        ncore = nk.get(made)
        dn = _clipz((n - p["actual_cpi"]) * 4)
        dc = _clipz((ncore - p["actual_core"]) * 4) if ncore is not None and p.get("actual_core") is not None else 0.0
        done = bool(rel) and r.get("actual_cpi") is not None
        base = {"made": made, "settle": rel if done else None}
        out["cpi_mm_accel_cle"].append({**base, "x": [dn, dc], "y": (int(r["actual_cpi"] > p["actual_cpi"]) if done else None)})
        if ncore is not None and p.get("actual_core") is not None and (not done or r.get("actual_core") is not None):
            out["cpicore_mm_accel_cle"].append({**base, "x": [dc, dn],
                                                "y": (int(r["actual_core"] > p["actual_core"]) if done else None)})
        out["cpi_mm_above_nowcast"].append({**base, "x": [dn, dc], "y": (int(r["actual_cpi"] > n) if done else None)})
    return out


def cpi_release_days(cle: list[dict]) -> list[str]:
    return sorted({r["release"] for r in cle if r.get("release")})


class InsiderFeat:
    """5-filing-day sum of distinct issuers with Form 4 open-market purchases, z vs the trailing 250 filing days.
    Uses filing dates strictly before made."""

    def __init__(self, rows: list[tuple[str, float, float]]):
        self.days = [r[0] for r in rows]
        self.ps = [0.0]
        self.ps2 = [0.0]
        for r in rows:
            self.ps.append(self.ps[-1] + r[1])
        b5 = [0.0] * len(rows)
        for i in range(len(rows)):
            b5[i] = self.ps[i + 1] - self.ps[max(0, i - 4)]
        self.b5 = b5
        self.last = self.days[-1] if self.days else None

    def x(self, made: str) -> float | None:
        i = bisect.bisect_left(self.days, made) - 1  # last filing day < made
        if i < 255 or (self.last and made > _bl().add_weekdays(self.last, 5)):
            return None
        w = self.b5[i - 250:i]
        m = sum(w) / len(w)
        sd = math.sqrt(max(1e-9, sum((v - m) ** 2 for v in w) / len(w)))
        return _clipz((self.b5[i] - m) / sd)


def add_questions(qs: dict, corpus: dict, open_tail: bool = False) -> None:
    """Mutates qs (question -> rows) with the D-153 set. Each sub-block fails alone."""
    bl = _bl()
    fomc = corpus.get("fomc")
    for name, pts, lr in (("ust2y", corpus.get("ust2y"), False),
                          ("us2s10s", spread(corpus["ust10y"], corpus["ust2y"]) if corpus.get("ust2y") else None, False),
                          ("usdjpy", corpus.get("usdjpy"), True)):
        if pts and len(pts) > 400:
            qs.update(bl.series_questions(name, pts, lr, open_tail=open_tail))
    if corpus.get("effr") and corpus.get("fed_target_lo"):
        qs["effr_move_5d"] = effr_questions(corpus["effr"], corpus["fed_target_lo"], fomc, open_tail=open_tail)
    cle = corpus.get("cle")
    if cle:
        qs.update({k: v for k, v in cle_questions(cle, open_tail=open_tail).items() if v})
        rel = cpi_release_days(cle)
        if rel:
            first = rel[0]
            for s in ("ust10y", "eurusd"):
                base = qs.get(f"{s}_vol_5d")
                if base:
                    qs[f"{s}_vol_5d_cpi"] = [{**r, "x": r["x"] + [float(g)], "g": g} for r in base
                                             if r["made"] >= first
                                             for g in (bl.fomc_in_window(rel, r["made"], 5, include_made=False),)]
    ins = corpus.get("insider")
    if ins and qs.get("ust10y_dir_20d"):
        f = InsiderFeat(ins)
        rows = []
        for r in qs["ust10y_dir_20d"]:
            z = f.x(r["made"])
            if z is not None:
                rows.append({**r, "x": r["x"] + [z]})
        if rows:
            qs["ust10y_dir_20d_ins"] = rows

