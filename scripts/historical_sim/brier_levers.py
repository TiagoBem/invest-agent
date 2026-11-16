"""Brier levers (D-146): question design, online stacking / pooling, temperature scaling, a forward-only
predictability gate and split-conformal bands, all point-in-time, each scored with its own BSS.

Two families, never pooled into one Brier:

A. Model-only questions on the free PIT corpus (no host tokens). One forecast per made-day, scored when the
   label is revealed. Learners: online logistic regression with offset logit(PIT climatology) and L2 toward
   zero weights, i.e. the forecast starts at, and is shrunk toward, the base rate known at the time. A label
   enters the learner and the climatology only once its settle day is <= the made-day of the row being
   forecast (delayed-label queue), so multi-day horizons never see their own or overlapping future labels.
     ust10y_dir_5d / _20d, eurusd_dir_5d / _20d   time-series momentum horizons (Moskowitz-Ooi-Pedersen 2012)
     ust10y_vol_5d / eurusd_vol_5d                 5-day realized variance > trailing-250 median (vol clustering)
     ust10y_band80 / eurusd_band80                 next |change| <= trailing-250 80% quantile (band event)
     fed_hike_20d / fed_cut_20d                    FOMC target (upper) higher / lower 20 observations ahead;
                                                   features: 3m bill and 2y vs target (market pricing of policy)
     cpi_yoy_up                                    next CPI-U NSA print has a higher YoY than the current one;
                                                   feature: base effect (seasonal expected m/m minus the m/m
                                                   leaving the 12-month window)
   Conformal (reported, not a Brier question): adaptive conformal inference (Gibbs and Candes 2021) on the
   EWMA-scaled next change, nominal 80%; coverage and mean width vs the unscaled trailing quantile.

B. Combiners over the lived counterfactual rows (backtest/counterfactual.jsonl, D-143), per series:
     CLIM          expanding PIT base rate (outcomes settled on or before the made-day; 0.5 below 30)
     TEMP_BASE_M0  online temperature (Platt) scaling of BASE_M0 around CLIM, init at CLIM
     TEMP_ACTUAL   same on the host's final probability
     EQ_POOL_LF    equal linear pool of leakage-free components (CLIM, BASE_M0, RULE_CONTROL, ROLE_QNT, ROLE_MAC)
     BW_POOL_LF    Brier-weighted linear pool (exponential weights on discounted past Brier, fixed eta, gamma)
     BW_POOL_ALL   same, adding ACTUAL and the host role probabilities (leakage-risk tag)
     STACK_LF      online logistic stacking of component logits, offset logit(CLIM), L2 toward CLIM
     STACK_ALL     same with host components (leakage-risk tag)
     GATE_SMS      predictability gate: per row, the candidate with the lowest trailing-250 Brier among
                   released outcomes if its paired trailing advantage over CLIM has t <= -1; otherwise CLIM
   Paired loss differences vs CLIM and vs ACTUAL with a Newey-West (HAC) t; Romano-Wolf stepdown over the
   whole lever family vs CLIM (agent/hypotheses/multiple_testing). `better` needs HAC |t| >= 2, n >= 30 and,
   for promotion, Romano-Wolf p_adj < 0.05 plus a decision-log entry. Hyper-parameters below are fixed in
   advance; nothing is tuned on the evaluated outcomes.

Read-only on the corpus and on lessons / decisions / state. With --write it writes <root>/backtest/
BRIER_LEVERS.md and brier_levers.json only. The runner imports `packet_block` (next restart) to give the host
the model-only question forecasts of the as-of day plus their BSS on labels revealed by that day.

Usage: python3 -m scripts.historical_sim.brier_levers [--root lived] [--through DAY] [--write] [--no-rw]
"""
from __future__ import annotations

import argparse
import bisect
import heapq
import json
import math
import os
import sys
from datetime import date, datetime
from pathlib import Path

try:
    from .brier_decompose import murphy
except ImportError:  # plain script
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.historical_sim.brier_decompose import murphy  # type: ignore

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
from agent.hypotheses.multiple_testing import _hac_sd, romano_wolf  # noqa: E402

BL_VERSION = "hist-sim-brier-levers-3"  # D-153: extra questions; D-146/D-148 rows unchanged
# fixed in advance (D-146); not tuned on evaluated outcomes
WINDOW = 250
EWMA_LAMBDA = 0.94
LR = 0.02
L2 = 1e-3
MIN_CLIM = 30
CLIP = (0.02, 0.98)
POOL_ETA = 5.0
POOL_GAMMA = 0.995
GATE_WINDOW = 250
GATE_MIN = 100
GATE_T = -1.0
T_SIG = 2.0
MIN_N = 30
RW_ALPHA = 0.05
ACI_GAMMA = 0.005
BAND_Q = 0.80
EVAL_FROM = "2000-01-03"
LF_COMPONENTS = ("BASE_M0", "RULE_CONTROL", "ROLE_QNT", "ROLE_MAC")
HOST_COMPONENTS = ("ACTUAL", "ROLE_host_QNT", "ROLE_host_MAC")
LEAKAGE_RISK = {"TEMP_ACTUAL", "BW_POOL_ALL", "STACK_ALL", "GATE_SMS", "ACTUAL"}


# ---------------------------------------------------------------- utilities
def _clip(p: float) -> float:
    return min(CLIP[1], max(CLIP[0], p))


def logit(p: float) -> float:
    p = _clip(p)
    return math.log(p / (1 - p))


def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


class OnlineLogit:
    """Logistic regression with offset, SGD, L2 toward 0 (offset-only forecast = climatology)."""

    def __init__(self, k: int, lr: float = LR, l2: float = L2):
        self.w = [0.0] * k
        self.lr, self.l2 = lr, l2

    def p(self, x, off: float = 0.0) -> float:
        return _clip(sigmoid(off + sum(a * b for a, b in zip(self.w, x))))

    def update(self, x, y: int, off: float = 0.0) -> None:
        g = self.p(x, off) - y
        self.w = [wi - self.lr * (g * xi + self.l2 * wi) for wi, xi in zip(self.w, x)]


class Clim:
    def __init__(self):
        self.n = 0
        self.y = 0

    def p(self) -> float:
        return _clip(self.y / self.n) if self.n >= MIN_CLIM else 0.5

    def add(self, y: int) -> None:
        self.n += 1
        self.y += y


def hac_t(d: list[float]) -> float | None:
    n = len(d)
    if n < 2:
        return None
    m = sum(d) / n
    if all(abs(x - m) < 1e-15 for x in d):
        return 0.0 if abs(m) < 1e-15 else math.copysign(99.0, m)
    return max(-99.0, min(99.0, math.sqrt(n) * m / _hac_sd(d)))


def verdict(t: float | None, n: int) -> str:
    """t on (lever loss - reference loss): negative is better."""
    if t is None or n < MIN_N or abs(t) < T_SIG:
        return "not_demonstrated"
    return "better" if t < 0 else "worse"


# ---------------------------------------------------------------- A. questions
def walk(rows: list[dict], nfeat: int, naive: tuple[int, ...] = ()) -> list[dict]:
    """PIT online forecast. rows sorted by made; each has made, settle, x, y. Label released when settle <= made.
    `naive` = feature indices of a persistence-type reference learner (same updates), reported as a second
    reference so that a BSS earned by plain persistence is not read as model skill.

    D-148: a row may carry `g` (a group known at the made-day, e.g. "a scheduled FOMC decision falls in the window").
    The model offset is then the PIT climatology of that group (`cclim`, once the group has MIN_CLIM settled
    labels; the unconditional climatology before), while `clim` (the BSS reference) stays unconditional and the
    naive learner keeps the unconditional offset, so a gain from the calendar shows in BSS vs clim and vs naive.
    A row with y None (open tail, label not yet known) is forecast and never enters any learner."""
    lm, nv, cl, pend, out = OnlineLogit(nfeat), OnlineLogit(len(naive)), Clim(), [], []
    gcl: dict = {}
    for i, r in enumerate(rows):
        while pend and pend[0][0] <= r["made"]:
            _, j = heapq.heappop(pend)
            q = rows[j]
            lm.update(q["x"], q["y"], logit(q["_off"]))
            nv.update([q["x"][k] for k in naive], q["y"], logit(q["_clim"]))
            cl.add(q["y"])
            if "g" in q:
                gcl.setdefault(q["g"], Clim()).add(q["y"])
        c = cl.p()
        r["_clim"] = c
        cc = c
        if "g" in r:
            g = gcl.get(r["g"])
            cc = g.p() if g is not None and g.n >= MIN_CLIM else c
        r["_off"] = cc
        out.append({"made": r["made"], "settle": r["settle"], "y": r["y"], "clim": c, "half": 0.5, "cclim": cc,
                    "p": lm.p(r["x"], logit(cc)),
                    "naive": nv.p([r["x"][k] for k in naive], logit(c)) if naive else c})
        if r["y"] is not None and r["settle"] is not None:
            heapq.heappush(pend, (r["settle"], i))
    return out


def _sorted_pts(raw) -> list[tuple[str, float]]:
    return sorted((r["obs"], float(r["value"])) for r in raw if r.get("value") is not None)


def _chg(v: list[float], logret: bool) -> list[float]:
    return [(math.log(b / a) if logret else b - a) for a, b in zip(v, v[1:])]


def _ewma_sd(ch: list[float], t: int, span: int = 60) -> float:
    e = 0.0
    for x in ch[max(0, t - span):t + 1]:
        e = EWMA_LAMBDA * e + (1 - EWMA_LAMBDA) * x * x
    return math.sqrt(e) + 1e-12


def _asof(pts: list[tuple[str, float]], day: str):
    keys = [o for o, _ in pts]
    i = bisect.bisect_right(keys, day) - 1
    return pts[i][1] if i >= 0 else None


def series_questions(name: str, pts: list[tuple[str, float]], logret: bool,
                     aux: list[tuple[str, float]] | None = None, *, fomc: list[str] | None = None,
                     gdelt: "GdeltFeat | None" = None, open_tail: bool = False) -> dict[str, list[dict]]:
    """Direction 5d/20d, 5d vol and 80% band rows for one daily series. Features use obs <= made only.
    D-148: with `fomc` (scheduled decision days) adds `<name>_vol_5d_cal` (group = a scheduled FOMC decision in the
    next 5 weekdays); with `gdelt` adds `<name>_dir_5d_g` / `<name>_vol_5d_g` (news-tone z-scores from event dates
    strictly before the made-day). `open_tail` also emits the newest rows whose label is not yet known (y None),
    which is what a live registration needs; default False leaves the D-146 rows unchanged."""
    obs = [o for o, _ in pts]
    v = [x for _, x in pts]
    ch = _chg(v, logret)  # ch[k] is the change ending at obs[k+1]
    rv5 = [sum(x * x for x in ch[k - 4:k + 1]) for k in range(4, len(ch))]  # rv5[k-4] ends at obs[k+1]
    akeys = [o for o, _ in aux] if aux else []
    out: dict[str, list[dict]] = {f"{name}_dir_5d": [], f"{name}_dir_20d": [], f"{name}_vol_5d": [],
                                  f"{name}_band80": []}
    if fomc is not None:
        out[f"{name}_vol_5d_cal"] = []
    if gdelt is not None:
        out[f"{name}_dir_5d_g"] = []
        out[f"{name}_vol_5d_g"] = []
    for t in range(WINDOW + 70, len(v) if open_tail else len(v) - 1):
        k = t - 1  # last change known at obs[t]
        sd = _ewma_sd(ch, k)
        ab = sorted(abs(x) for x in ch[k - WINDOW + 1:k + 1])
        med = ab[len(ab) // 2] + 1e-12
        q80 = ab[int(BAND_Q * len(ab))] + 1e-12

        def lvl(a, b):
            return (math.log(v[a] / v[b]) if logret else v[a] - v[b])
        mom5, mom20, mom60 = (lvl(t, t - 5) / (sd * math.sqrt(5)), lvl(t, t - 20) / (sd * math.sqrt(20)),
                              lvl(t, t - 60) / (sd * math.sqrt(60)))
        ax20 = 0.0
        if aux:
            i = bisect.bisect_right(akeys, obs[t]) - 1
            if i >= 21:
                ach = [aux[j][1] - aux[j - 1][1] for j in range(max(1, i - 60), i + 1)]
                asd = math.sqrt(sum(x * x for x in ach) / len(ach)) + 1e-9
                ax20 = (aux[i][1] - aux[i - 20][1]) / (asd * math.sqrt(20))
        clipz = lambda z: max(-4.0, min(4.0, z))  # noqa: E731
        xd = [clipz(mom5), clipz(mom20), clipz(mom60), clipz(ax20)]
        gx = gdelt.x(obs[t]) if gdelt is not None else None
        for h, key in ((5, f"{name}_dir_5d"), (20, f"{name}_dir_20d")):
            if t + h < len(v):
                row = {"made": obs[t], "settle": obs[t + h], "x": xd, "y": 1 if v[t + h] > v[t] else 0}
            elif open_tail:
                row = {"made": obs[t], "settle": None, "x": xd, "y": None}
            else:
                continue
            out[key].append(row)
            if h == 5 and gx is not None:
                out[f"{name}_dir_5d_g"].append({**row, "x": xd + gx})
        r5 = rv5[max(0, k - 4 - WINDOW + 1):k - 4 + 1]
        if (t + 5 < len(v) or open_tail) and len(r5) >= 100:
            m5 = sorted(r5)[len(r5) // 2] + 1e-18
            done = t + 5 < len(v)
            fut = sum(x * x for x in ch[t:t + 5]) if done else None
            xv = [math.log(5 * sd * sd / m5), math.log(rv5[k - 4] / m5 + 1e-6) / 3.0]
            row = {"made": obs[t], "settle": obs[t + 5] if done else None, "x": xv,
                   "y": (1 if fut > m5 else 0) if done else None}
            out[f"{name}_vol_5d"].append(row)
            if fomc is not None:
                f5 = fomc_in_window(fomc, obs[t], 5, include_made=False)
                out[f"{name}_vol_5d_cal"].append({**row, "x": xv + [float(f5)], "g": f5})
            if gx is not None:
                out[f"{name}_vol_5d_g"].append({**row, "x": xv + gx})
        if t + 1 < len(v):
            out[f"{name}_band80"].append({"made": obs[t], "settle": obs[t + 1],
                                          "x": [math.log(sd / q80), math.log(abs(ch[k]) / q80 + 1e-3) / 5.0],
                                          "y": 1 if abs(ch[t]) <= q80 else 0})
    return out


def fed_questions(target: list[tuple[str, float]], bill3m, ust2y, h: int = 20, *, fomc: list[str] | None = None,
                  open_tail: bool = False) -> dict[str, list[dict]]:
    """FOMC target (upper) higher / lower h observations ahead. D-148: with `fomc` (scheduled decision days) adds
    `fed_hike_20d_cal` / `fed_cut_20d_cal`: group m = a scheduled decision on a weekday in [made, made + h weekdays)
    (the schedule is published before the year starts), market-pricing features interacted with m, offset = the
    PIT climatology of the group. Unscheduled moves stay in the label (they are what the no-meeting group learns)."""
    obs = [o for o, _ in target]
    tv = [x for _, x in target]
    out: dict[str, list[dict]] = {"fed_hike_20d": [], "fed_cut_20d": []}
    if fomc is not None:
        out["fed_hike_20d_cal"], out["fed_cut_20d_cal"] = [], []
    for t in range(25, len(tv) if open_tail else len(tv) - h):
        b3, b3l, y2 = _asof(bill3m, obs[t]), _asof(bill3m, obs[t - 20]), _asof(ust2y, obs[t])
        if b3 is None or b3l is None or y2 is None:
            continue
        s3, s2, d3 = b3 - tv[t], y2 - tv[t], b3 - b3l
        recent = tv[t] - tv[t - 20]
        x = [s3, s2, d3, max(-1.0, min(1.0, recent))]
        done = t + h < len(tv)
        base = {"made": obs[t], "settle": obs[t + h] if done else None, "x": x}
        yh = (1 if tv[t + h] > tv[t] + 1e-9 else 0) if done else None
        yc = (1 if tv[t + h] < tv[t] - 1e-9 else 0) if done else None
        out["fed_hike_20d"].append({**base, "y": yh})
        out["fed_cut_20d"].append({**base, "y": yc})
        if fomc is not None:
            m = fomc_in_window(fomc, obs[t], h, include_made=True)
            xc = [a * m for a in x] + [float(m), x[3]]
            out["fed_hike_20d_cal"].append({**base, "x": xc, "g": m, "y": yh})
            out["fed_cut_20d_cal"].append({**base, "x": xc, "g": m, "y": yc})
    return out


def add_weekdays(day: str, n: int) -> str:
    d = date.fromisoformat(day)
    while n > 0:
        d = d.fromordinal(d.toordinal() + 1)
        if d.weekday() < 5:
            n -= 1
    return d.isoformat()


def fomc_in_window(fomc: list[str], made: str, n: int, include_made: bool) -> int:
    """1 if a scheduled FOMC decision day falls in [made, made+n weekdays) (include_made) or (made, made+n wd]."""
    hi = add_weekdays(made, n)
    if include_made:
        i = bisect.bisect_left(fomc, made)
        return int(i < len(fomc) and fomc[i] < hi)
    i = bisect.bisect_right(fomc, made)
    return int(i < len(fomc) and fomc[i] <= hi)


class GdeltFeat:
    """Daily GDELT aggregates -> 3 z-scores (5-day mean vs trailing 250 days), event dates strictly before made."""
    METRICS = ("conflict_share", "us_goldstein", "us_share")

    def __init__(self, rows: list[dict]):
        self.days = [r["obs"] for r in rows]
        cols = []
        for r in rows:
            tot = r["events"] or 1.0
            ut = r["us_events"] or 0.0
            cols.append((r["conflict"] / tot, (r["us_goldstein_sum"] / ut) if ut else 0.0, ut / tot))
        self.ps = [[0.0] for _ in self.METRICS]
        self.ps2 = [[0.0] for _ in self.METRICS]
        for c in cols:
            for j, val in enumerate(c):
                self.ps[j].append(self.ps[j][-1] + val)
                self.ps2[j].append(self.ps2[j][-1] + val * val)
        self.last = self.days[-1] if self.days else None

    def x(self, made: str) -> list[float] | None:
        i = bisect.bisect_left(self.days, made)  # rows [0, i) have event date < made
        if i < 260 or (self.last and made > add_weekdays(self.last, 5)):
            return None
        out = []
        for j in range(len(self.METRICS)):
            s5 = (self.ps[j][i] - self.ps[j][i - 5]) / 5
            n = 250
            m = (self.ps[j][i] - self.ps[j][i - n]) / n
            var = max(1e-12, (self.ps2[j][i] - self.ps2[j][i - n]) / n - m * m)
            out.append(max(-4.0, min(4.0, (s5 - m) / math.sqrt(var))))
        return out


def cpi_questions(cpi_raw: list[dict]) -> dict[str, list[dict]]:
    pts = sorted((r["obs"], float(r["value"]), r["pub"][:10]) for r in cpi_raw if r.get("value") is not None)
    mom = [None] + [math.log(b[1] / a[1]) for a, b in zip(pts, pts[1:])]
    rows = []
    for t in range(13 + 60, len(pts) - 1):
        yoy = math.log(pts[t][1] / pts[t - 12][1])
        yoy_n = math.log(pts[t + 1][1] / pts[t - 11][1])
        # expected next m/m: same-calendar-month average over the previous 5 years (all published by now)
        same = [mom[t + 1 - 12 * j] for j in range(1, 6)]
        drop = mom[t + 1 - 12]  # the m/m leaving the YoY window
        trend = sum(mom[t - 2:t + 1]) / 3 - sum(mom[t - 14:t - 11]) / 3  # recent 3m vs same 3m a year ago
        x = [(sum(same) / 5 - drop) * 100, trend * 100]
        rows.append({"made": pts[t][2], "settle": pts[t + 1][2], "x": x, "y": 1 if yoy_n > yoy + 1e-12 else 0})
    return {"cpi_yoy_up": rows}


def aci_band(pts: list[tuple[str, float]], logret: bool, lo: str, hi: str | None) -> dict:
    """Adaptive conformal (Gibbs-Candes) on |change|/EWMA sd, nominal BAND_Q; vs unscaled trailing quantile."""
    v = [x for _, x in pts]
    obs = [o for o, _ in pts]
    ch = _chg(v, logret)
    alpha_t, target = 1 - BAND_Q, 1 - BAND_Q
    cov = cov0 = n = 0
    w = w0 = 0.0
    for t in range(WINDOW + 70, len(v) - 1):
        k = t - 1
        sd = _ewma_sd(ch, k)
        sc = sorted(abs(ch[j]) / _ewma_sd(ch, j - 1) for j in range(k - WINDOW + 1, k + 1))
        q = sc[min(len(sc) - 1, max(0, int(math.ceil((1 - alpha_t) * len(sc))) - 1))] * sd
        ab = sorted(abs(x) for x in ch[k - WINDOW + 1:k + 1])
        q0 = ab[int(BAND_Q * len(ab))]
        hit = abs(ch[t]) <= q
        alpha_t = min(0.99, max(0.001, alpha_t + ACI_GAMMA * (target - (0 if hit else 1))))
        if obs[t] >= lo and (hi is None or obs[t + 1] <= hi):
            n += 1
            cov += hit
            cov0 += abs(ch[t]) <= q0
            w += 2 * q
            w0 += 2 * q0
    if not n:
        return {"n": 0}
    return {"n": n, "nominal": BAND_Q, "coverage_aci": round(cov / n, 4), "coverage_unscaled": round(cov0 / n, 4),
            "mean_width_aci": w / n, "mean_width_unscaled": w0 / n,
            "width_ratio": round((w / n) / (w0 / n), 4) if w0 else None}


def score_rows(fc: list[dict], lo: str, hi: str | None, key: str = "p", ref: str = "clim") -> dict:
    sel = [r for r in fc if r["y"] is not None and r["made"] >= lo and (hi is None or r["settle"] <= hi)]
    if not sel:
        return {"n": 0}
    n = len(sel)
    bm = [(r[key] - r["y"]) ** 2 for r in sel]
    bc = [(r[ref] - r["y"]) ** 2 for r in sel]
    d = [a - b for a, b in zip(bm, bc)]
    t = hac_t(d)
    m = murphy([r[key] for r in sel], [r["y"] for r in sel])
    br, cl = sum(bm) / n, sum(bc) / n
    yr: dict[str, list] = {}
    for r, a, b in zip(sel, bm, bc):
        yr.setdefault(r["made"][:4], [0.0, 0.0, 0])
        yr[r["made"][:4]][0] += a
        yr[r["made"][:4]][1] += b
        yr[r["made"][:4]][2] += 1
    return {"by_year": {y: {"n": v[2], "bss": round(1 - v[0] / v[1], 3)} for y, v in sorted(yr.items()) if v[1] > 0},
            "n": n, "first": sel[0]["made"], "last": sel[-1]["made"], "brier": round(br, 5),
            "brier_ref": round(cl, 5), "bss": round(1 - br / cl, 4) if cl else None,
            "t_hac": None if t is None else round(t, 2), "verdict": verdict(t, n),
            "base_rate": round(m["base_rate"], 4), "rel": round(m["rel"], 5), "res": round(m["res"], 5),
            "unc": round(m["unc"], 5), "sharpness": round(m["sharpness"], 4), "_d": d}


def _norm_p(t: float) -> float:
    return math.erfc(abs(t) / math.sqrt(2))


def holm(qres: dict, alpha: float = RW_ALPHA) -> None:
    """Holm-Bonferroni over the question family (two-sided normal p from the HAC t vs climatology)."""
    ks = [k for k, r in qres.items() if r.get("n") and r.get("t_hac") is not None]
    ps = sorted((_norm_p(qres[k]["t_hac"]), k) for k in ks)
    m, prev = len(ps), 0.0
    for i, (p, k) in enumerate(ps):
        prev = max(prev, min(1.0, (m - i) * p))
        qres[k]["holm_p_adj"] = round(prev, 5)
        qres[k]["holm_better"] = qres[k]["verdict"] == "better" and prev < alpha


def load_corpus(cache: Path) -> dict:
    agg = cache / "agg"
    ext = json.loads((agg / "pit_ext.json").read_text(encoding="utf-8"))["series"]
    out = {"ust10y": _sorted_pts(json.loads((agg / "ust_10y.json").read_text(encoding="utf-8"))),
           "eurusd": _sorted_pts(json.loads((agg / "eurusd.json").read_text(encoding="utf-8"))),
           "ust2y": _sorted_pts(ext["ust2y"]), "ust3m": _sorted_pts(ext["ust3m"]),
           "fed_target_hi": _sorted_pts(ext["fed_target_hi"]),
           "cpi": json.loads((agg / "cpi_nsa.json").read_text(encoding="utf-8"))}
    # D-148 optional channels (prepare_events.py): scheduled FOMC decision days, GDELT daily aggregates
    try:
        cal = json.loads((agg / "fomc_calendar.json").read_text(encoding="utf-8"))
        out["fomc"] = sorted(r["decision"] for r in cal["scheduled"])
    except (OSError, ValueError, KeyError):
        pass
    try:
        out["gdelt"] = json.loads((agg / "gdelt_daily.json").read_text(encoding="utf-8"))["rows"]
    except (OSError, ValueError, KeyError):
        pass
    # D-153 channels (prepare_d153.py): more PIT series already in pit_ext, Cleveland Fed nowcast vintages, SEC Form 4
    for k in ("ust30y", "usdjpy", "effr", "fed_target_lo"):
        if k in ext:
            out[k] = _sorted_pts(ext[k])
    try:
        out["cle"] = json.loads((agg / "cle_nowcast.json").read_text(encoding="utf-8"))["rows"]
        out["cle_days"] = sorted({(d, 0.0) for r in out["cle"] for d, _ in r.get("nowcast_cpi") or []})
    except (OSError, ValueError, KeyError):
        pass
    try:
        out["insider"] = [(r["obs"], float(r["buy_issuers"]), float(r["sell_issuers"])) for r in
                          json.loads((agg / "sec_insider.json").read_text(encoding="utf-8"))["rows"]]
    except (OSError, ValueError, KeyError):
        pass
    return out


def truncate(corpus: dict, day: str) -> dict:
    """Corpus as observed by `day` (obs <= day; CPI by pub date; GDELT by event date < day). Used by the PIT
    invariance test. The FOMC schedule is not truncated: it is published before the year starts."""
    out = {k: [p for p in v if p[0] <= day] for k, v in corpus.items() if k not in ("cpi", "fomc", "gdelt", "cle")}
    if "cle" in corpus:  # D-153: vintages dated <= day; an actual only once its release day is <= day
        out["cle"] = [{**r, "nowcast_cpi": [x for x in r.get("nowcast_cpi") or [] if x[0] <= day],
                       "nowcast_core": [x for x in r.get("nowcast_core") or [] if x[0] <= day],
                       **({} if r.get("release") and r["release"] <= day else
                          {"release": None, "actual_cpi": None, "actual_core": None})}
                      for r in corpus["cle"]]
    out["cpi"] = [r for r in corpus["cpi"] if r["pub"][:10] <= day]
    if "fomc" in corpus:
        out["fomc"] = list(corpus["fomc"])
    if "gdelt" in corpus:
        out["gdelt"] = [r for r in corpus["gdelt"] if r["obs"] < day]
    return out


def question_forecasts(corpus: dict, open_tail: bool = False) -> dict[str, list[dict]]:
    qs: dict[str, list[dict]] = {}
    fomc = corpus.get("fomc")
    gd = GdeltFeat(corpus["gdelt"]) if corpus.get("gdelt") else None
    qs.update(series_questions("ust10y", corpus["ust10y"], False, corpus["ust2y"], fomc=fomc, gdelt=gd,
                               open_tail=open_tail))
    qs.update(series_questions("eurusd", corpus["eurusd"], True, corpus["ust2y"], fomc=fomc, gdelt=gd,
                               open_tail=open_tail))
    qs.update(fed_questions(corpus["fed_target_hi"], corpus["ust3m"], corpus["ust2y"], fomc=fomc, open_tail=open_tail))
    qs.update(cpi_questions(corpus["cpi"]))
    try:  # D-153 questions; a failure never removes the D-146 / D-148 set
        from .d153_questions import add_questions
        add_questions(qs, corpus, open_tail=open_tail)
    except (KeyError, ValueError, IndexError, ZeroDivisionError, TypeError):
        pass
    out = {k: walk(r, len(r[0]["x"]), NAIVE.get(k.split("_", 1)[1] if not k.startswith(("fed", "cpi")) else k, ()))
           if r else [] for k, r in qs.items()}
    # D-148: equal linear pool of the D-146 Fed learner and its calendar variant (fixed 1/2 weights, no tuning).
    # Both inputs are PIT forecasts of the same row, so the pool is PIT. Disclosure: the pool was chosen after the
    # calendar variant was seen to help hikes and hurt cuts in 2001; its live record from D-148 is the clean test.
    for q in ("fed_cut_20d", "fed_hike_20d"):
        a, b = out.get(q), out.get(q + "_cal")
        if a and b and len(a) == len(b) and all(x["made"] == y["made"] for x, y in zip(a, b)):
            out[q + "_pool"] = [{**x, "p": _clip(0.5 * (x["p"] + y["p"])), "cclim": y["cclim"]} for x, y in zip(a, b)]
    return out


# persistence-type reference per question (feature indices into x); direction has none (reference = CLIM)
NAIVE = {"vol_5d": (1,), "band80": (1,), "fed_hike_20d": (3,), "fed_cut_20d": (3,), "cpi_yoy_up": (1,),
         "vol_5d_cal": (1,), "vol_5d_g": (1,), "fed_hike_20d_cal": (5,), "fed_cut_20d_cal": (5,),
         # D-153
         "cpi_mm_accel_cle": (0,), "cpicore_mm_accel_cle": (0,), "cpi_mm_above_nowcast": (0,), "move_5d": (3,),
         "vol_5d_cpi": (1,)}


QUESTION_DOC = {
    "dir_5d": "level higher 5 observations ahead (ties = not up)",
    "dir_20d": "level higher 20 observations ahead (ties = not up)",
    "vol_5d": "next 5-day realized variance > trailing-250 median of 5-day realized variance",
    "band80": "next |change| <= trailing-250 80% quantile of |change|",
    "fed_hike_20d": "FOMC target (upper) higher 20 observations ahead",
    "fed_cut_20d": "FOMC target (upper) lower 20 observations ahead",
    "cpi_yoy_up": "next CPI-U NSA print has a higher YoY than the current print",
    "fed_hike_20d_cal": "FOMC target (upper) higher 20 observations ahead; scheduled-meeting calendar (D-148)",
    "fed_cut_20d_cal": "FOMC target (upper) lower 20 observations ahead; scheduled-meeting calendar (D-148)",
    "vol_5d_cal": "next 5-day realized variance > trailing-250 median; FOMC decision in the window (D-148)",
    "vol_5d_g": "next 5-day realized variance > trailing-250 median; GDELT news z-scores (D-148, research)",
    "dir_5d_g": "level higher 5 observations ahead; GDELT news z-scores (D-148, research)",
    "fed_hike_20d_pool": "FOMC target higher in 20 obs; equal pool of fed_hike_20d and fed_hike_20d_cal (D-148)",
    "fed_cut_20d_pool": "FOMC target lower in 20 obs; equal pool of fed_cut_20d and fed_cut_20d_cal (D-148)",
}


QUESTION_DOC.update({
    "effr_move_5d": "EFFR minus target floor changes by >= 1 bp over the next 5 obs (D-153)",
    "cpi_mm_accel_cle": "next CPI m/m print > previous print; Cleveland Fed nowcast feature (D-153)",
    "cpicore_mm_accel_cle": "next core CPI m/m print > previous print; Cleveland Fed nowcast feature (D-153)",
    "cpi_mm_above_nowcast": "next CPI m/m print > Cleveland Fed nowcast on the eve (surprise sign; D-153)",
    "vol_5d_cpi": "next 5-day realized variance > trailing-250 median; CPI release in the window (D-153)",
    "dir_20d_ins": "level higher 20 obs ahead; SEC Form 4 purchase-breadth z feature (D-153, research)",
})


def _qdoc(k: str) -> str:
    for suf, d in sorted(QUESTION_DOC.items(), key=lambda kv: -len(kv[0])):
        if k.endswith(suf):
            return d
    return ""


# ---------------------------------------------------------------- B. combiners over lived rows
def _read_rows(root: Path) -> list[dict]:
    p = root / "backtest" / "counterfactual.jsonl"
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if (r.get("backtest") or {}).get("strategies"):
                out.append(r)
    return out


def combine(rows: list[dict]) -> list[dict]:
    """rows: one series, any order. Returns per row the p of every lever (PIT, delayed-label updates)."""
    rows = sorted(rows, key=lambda r: (r["made_day"], r["settle_day"]))
    comps_lf = [c for c in LF_COMPONENTS if all(c in r["backtest"]["strategies"] for r in rows)]
    comps_all = comps_lf + [c for c in HOST_COMPONENTS if all(c in r["backtest"]["strategies"] for r in rows)]
    cl = Clim()
    temp_b, temp_a = OnlineLogit(1), OnlineLogit(1)
    st_lf, st_all = OnlineLogit(len(comps_lf)), OnlineLogit(len(comps_all))
    pool_names = ["CLIM"] + comps_all
    S = {k: 0.0 for k in pool_names}
    hist: list[dict] = []  # released rows with their lever losses (for the gate)
    pend: list = []
    out = []
    for i, r in enumerate(rows):
        while pend and pend[0][0] <= r["made_day"]:
            _, j = heapq.heappop(pend)
            q = out[j]
            y = q["y"]
            off = logit(q["CLIM"])
            temp_b.update([q["_zb"]], y, off)
            temp_a.update([q["_za"]], y, off)
            st_lf.update(q["_zlf"], y, off)
            st_all.update(q["_zall"], y, off)
            for k in S:
                S[k] = POOL_GAMMA * S[k] + (q["_comp"][k] - y) ** 2
            cl.add(y)
            hist.append(q)
        s = r["backtest"]["strategies"]
        c = cl.p()
        off = logit(c)
        comp = {"CLIM": c, **{k: _clip(float(s[k]["p"])) for k in comps_all}}
        zb = logit(comp["BASE_M0"]) if "BASE_M0" in comp else 0.0
        za = logit(comp["ACTUAL"]) if "ACTUAL" in comp else 0.0
        zlf = [logit(comp[k]) for k in comps_lf]
        zall = [logit(comp[k]) for k in comps_all]

        def pool(names):
            m = min(S[k] for k in names)
            ws = {k: math.exp(-POOL_ETA * (S[k] - m)) for k in names}
            tot = sum(ws.values())
            return sum(ws[k] * comp[k] for k in names) / tot
        y = 1 if r["up"] else 0
        lv = {"CLIM": c, "ACTUAL": comp.get("ACTUAL", 0.5),
              "TEMP_BASE_M0": temp_b.p([zb], off), "TEMP_ACTUAL": temp_a.p([za], off),
              "EQ_POOL_LF": sum(comp[k] for k in ["CLIM"] + comps_lf) / (1 + len(comps_lf)),
              "BW_POOL_LF": pool(["CLIM"] + comps_lf), "BW_POOL_ALL": pool(pool_names),
              "STACK_LF": st_lf.p(zlf, off), "STACK_ALL": st_all.p(zall, off)}
        # forward-only predictability gate over trailing released rows
        cands = ["ACTUAL", "TEMP_BASE_M0", "EQ_POOL_LF", "BW_POOL_LF", "STACK_LF", "STACK_ALL"]
        g, gsrc = c, "CLIM"
        tail = hist[-GATE_WINDOW:]
        if len(tail) >= GATE_MIN:
            best, bt = None, None
            for k in cands:
                d = [(h[k] - h["y"]) ** 2 - (h["CLIM"] - h["y"]) ** 2 for h in tail]
                m = sum(d) / len(d)
                if bt is None or m < bt[0]:
                    best, bt = k, (m, d)
            tt = hac_t(bt[1])
            if bt[0] < 0 and tt is not None and tt <= GATE_T:
                g, gsrc = lv[best], best
        lv["GATE_SMS"] = g
        rec = {"made": r["made_day"], "settle": r["settle_day"], "y": y, **lv, "_gate_src": gsrc,
               "_zb": zb, "_za": za, "_zlf": zlf, "_zall": zall, "_comp": comp,
               "_leak": bool(r.get("parametric_leakage_risk"))}
        out.append(rec)
        heapq.heappush(pend, (r["settle_day"], i))
    return out


LEVERS = ["ACTUAL", "TEMP_BASE_M0", "TEMP_ACTUAL", "EQ_POOL_LF", "BW_POOL_LF", "BW_POOL_ALL",
          "STACK_LF", "STACK_ALL", "GATE_SMS"]


def score_levers(fc: list[dict], hi: str | None, rw: bool = True) -> dict:
    res = {}
    for k in LEVERS:
        a = score_rows(fc, EVAL_FROM, hi, key=k, ref="CLIM")
        b = score_rows(fc, EVAL_FROM, hi, key=k, ref="ACTUAL") if k != "ACTUAL" else None
        if not a.get("n"):
            continue
        res[k] = {kk: vv for kk, vv in a.items() if kk != "_d"}
        res[k]["leakage_risk"] = k in LEAKAGE_RISK
        res[k]["_d"] = a["_d"]
        if b:
            res[k]["vs_actual"] = {"d_brier": round(a["brier"] - b["brier_ref"], 5), "t_hac": b["t_hac"],
                                   "verdict": b["verdict"]}
    if rw and len(res) >= 2:
        names = list(res)
        d = [[-x for x in res[k]["_d"]] for k in names]  # larger = better than CLIM
        try:
            rr = romano_wolf(d, n_boot=500, mean_block=10)
            for k, v in zip(names, rr):
                res[k]["rw_p_adj_vs_clim"] = round(v["p_adj"], 4)
        except (ZeroDivisionError, ValueError):
            pass
    for k in res:
        res[k].pop("_d", None)
        v = res[k]
        v["promotable"] = (v["verdict"] == "better" and (v.get("vs_actual") or {}).get("verdict") == "better"
                           and v.get("rw_p_adj_vs_clim", 1.0) < RW_ALPHA)
    return res


# ---------------------------------------------------------------- run / render / packet
def prev_day(day: str) -> str:
    return date.fromordinal(date.fromisoformat(day).toordinal() - 1).isoformat()


def run(cache: Path, root: Path | None, hi: str | None, rw: bool = True, full_sample: bool = False) -> dict:
    """hi = the tree's last as-of day. Model questions use labels with settle < hi (an observation dated on the
    as-of day is not yet published at the 21:00 UTC decision instant for UST / FOMC series); lived rows use the
    tree's own settle_day <= hi."""
    corpus = load_corpus(cache)
    qf = question_forecasts(corpus)
    qhi = prev_day(hi) if hi else None
    qres = {}
    for k, fc in qf.items():
        s = score_rows(fc, EVAL_FROM, qhi)
        s.pop("_d", None)
        extra = {}
        for ref in ("half", "naive"):
            e = score_rows(fc, EVAL_FROM, qhi, ref=ref)
            if e.get("n"):
                extra[f"bss_vs_{ref}"] = e["bss"]
                extra[f"t_hac_vs_{ref}"] = e["t_hac"]
                extra[f"verdict_vs_{ref}"] = e["verdict"]
        qres[k] = {"doc": _qdoc(k), **s, **extra}
    holm(qres)
    # D-148: one BSS per question, then a portfolio BSS where each question weighs once (never row-pooled)
    from agent.evaluation.model_questions import offline_portfolio
    port = {"live_set": offline_portfolio({"questions": qres}),
            "all_questions": offline_portfolio({"questions": qres}, tuple(sorted(qres))),
            "rule": "p_use = model where the question verdict is `better`, else climatology (BSS 0); "
                    "portfolio BSS = 1 - sum_q Brier_q / sum_q Brier_ref_q"}
    full = {}
    if full_sample:
        for k, fc in qf.items():
            sf = score_rows(fc, EVAL_FROM, None)
            sf.pop("_d", None)
            sf.pop("by_year", None)
            full[k] = sf
        port["live_set_full_corpus"] = offline_portfolio({"questions": full})
    conf = {s: aci_band(corpus[s], s == "eurusd", EVAL_FROM, qhi) for s in ("ust10y", "eurusd")}
    comb = {}
    if root is not None and (root / "backtest" / "counterfactual.jsonl").exists():
        rows = _read_rows(root)
        if hi:
            rows = [r for r in rows if r["settle_day"] <= hi]
        by: dict[str, list] = {}
        for r in rows:
            by.setdefault(r["series"], []).append(r)
        for s, R in sorted(by.items()):
            fc = combine(R)
            comb[s] = {"levers": score_levers(fc, hi, rw=rw and len(R) >= 200),
                       "gate_share_non_clim": round(sum(1 for x in fc if x["_gate_src"] != "CLIM") / len(fc), 4)}
    out = {"questions": qres, "conformal": conf, "combiners": comb, "portfolio": port}
    if full_sample:
        out["questions_full_corpus"] = full
    return out


def render_md(res: dict, meta: dict) -> str:
    L = ["# Brier levers (D-146, D-148)", "",
         f"- labels revealed through {meta['through']}; evaluation from {EVAL_FROM}; generated (Lisbon) {meta['generated_at_lisbon']}; {BL_VERSION}",
         "- Every row is point-in-time: features, thresholds, learner weights and the climatology reference use only "
         "data observed / labels settled on or before the made-day. Hyper-parameters fixed in advance.",
         "- BSS = 1 - Brier / Brier(reference). Reference = expanding PIT climatology. t = Newey-West HAC on the paired "
         "loss difference (overlapping horizons). `better`/`worse` only with |t| >= 2 and n >= 30.",
         "- One BSS per question; the questions are never pooled into one Brier. A low raw Brier on a lopsided question "
         "(e.g. Fed moves) is not edge; read BSS.", "",
         "## A. Model-only questions (no host tokens)", "",
         "| question | n | Brier | PIT clim | BSS | t (HAC) | verdict | Holm p | BSS vs 0.5 | BSS vs naive (t) | base rate | REL | RES |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in sorted(res["questions"].items()):
        if not r.get("n"):
            L.append(f"| {k} | 0 | | | | | | | | | | | |")
            continue
        L.append(f"| {k} | {r['n']} | {r['brier']:.5f} | {r['brier_ref']:.5f} | {r['bss']:+.4f} | {r['t_hac']} | "
                 f"{r['verdict']} | {r.get('holm_p_adj', '')} | {r.get('bss_vs_half', 0):+.4f} | "
                 f"{r.get('bss_vs_naive', 0):+.4f} ({r.get('t_hac_vs_naive', '')}) | {r['base_rate']:.3f} | "
                 f"{r['rel']:.5f} | {r['res']:.5f} |")
    L += [""] + [f"- {k} BSS by year: " + ", ".join(f"{y} {v['bss']:+.3f}" for y, v in r["by_year"].items())
                 for k, r in sorted(res["questions"].items()) if r.get("by_year")]
    L += ["", "Naive reference = online logistic on the persistence feature only (recent vol / recent target move / "
          "recent CPI trend); for direction questions it equals CLIM. Skill counts as model skill only where BSS vs "
          "naive is also positive."]
    pf = res.get("portfolio") or {}
    if pf:
        L += ["", "## Portfolio BSS (D-148; each question weighs once, never a row-pooled Brier)", ""]
        for name, v in pf.items():
            if isinstance(v, dict) and v.get("n_questions"):
                L.append(f"- {name}: portfolio BSS {v['portfolio_bss']:+.4f} (equal-weight mean BSS "
                         f"{v['mean_bss_equal_weight']:+.4f}; {v['n_questions']} questions: {', '.join(v['members'])})")
        L.append("- " + pf.get("rule", ""))
    if res.get("questions_full_corpus"):
        L += ["", f"## Full corpus ({EVAL_FROM} to the newest label; live-relevant, not lived-clock PIT)", "",
              "| question | n | Brier | PIT clim | BSS | t (HAC) | verdict |", "|---|---|---|---|---|---|---|"]
        for k, r in sorted(res["questions_full_corpus"].items()):
            if r.get("n"):
                L.append(f"| {k} | {r['n']} | {r['brier']:.5f} | {r['brier_ref']:.5f} | {r['bss']:+.4f} | "
                         f"{r['t_hac']} | {r['verdict']} |")
    L += ["", "## Conformal band (ACI, nominal 80%)", "",
          "| series | n | coverage ACI | coverage unscaled | width ratio ACI/unscaled |", "|---|---|---|---|---|"]
    for s, c in res["conformal"].items():
        if c.get("n"):
            L.append(f"| {s} | {c['n']} | {c['coverage_aci']:.3f} | {c['coverage_unscaled']:.3f} | {c['width_ratio']} |")
    L += ["", "## B. Combiners over the lived counterfactual rows", "",
          "Leakage-risk levers use the host's probabilities (parametric_leakage_risk); a gain there must be confirmed "
          "on leakage-free levers or post-cutoff live data.", ""]
    for s, v in res["combiners"].items():
        L += [f"### {s} (gate away from CLIM on {v['gate_share_non_clim']:.1%} of rows)", "",
              "| lever | n | Brier | BSS vs CLIM | t (HAC) | verdict | d vs ACTUAL | t | verdict | RW p_adj | leak | promotable |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for k, r in sorted(v["levers"].items(), key=lambda kv: kv[1]["brier"]):
            va = r.get("vs_actual") or {}
            L.append(f"| {k} | {r['n']} | {r['brier']:.5f} | {r['bss']:+.4f} | {r['t_hac']} | {r['verdict']} | "
                     f"{va.get('d_brier', '')} | {va.get('t_hac', '')} | {va.get('verdict', '')} | "
                     f"{r.get('rw_p_adj_vs_clim', '')} | {'yes' if r['leakage_risk'] else ''} | {'YES' if r['promotable'] else 'no'} |")
        L.append("")
    return "\n".join(L)


_QCACHE: dict = {}


def packet_block(cache: Path, as_of_day: str, keep: int = 0) -> dict | None:
    """Host packet block (evidence id `bt:levers`): the model-only question forecasts made on the last obs dated
    strictly before as_of_day, each with BSS on labels settled strictly before as_of_day. A forecast made on day m
    uses data dated <= m only (tested by truncation invariance), so the block is point-in-time at the 21:00 UTC
    decision instant even for series published the next morning."""
    key = str(cache)
    if key not in _QCACHE:
        try:
            _QCACHE[key] = question_forecasts(load_corpus(Path(cache)))
        except (OSError, ValueError, KeyError, IndexError):
            return None
    qf = _QCACHE[key]
    out = {}
    for k, fc in qf.items():
        made = [r["made"] for r in fc]
        i = bisect.bisect_left(made, as_of_day) - 1
        if i < 0:
            continue
        s = score_rows(fc, EVAL_FROM, prev_day(as_of_day))
        use = s.get("verdict") == "better"
        out[k] = {"made": fc[i]["made"], "p_model": round(fc[i]["p"], 4), "pit_climatology": round(fc[i]["clim"], 4),
                  "p_use": round(fc[i]["p"] if use else fc[i]["clim"], 4),
                  "bss_so_far": s.get("bss"), "t_hac": s.get("t_hac"), "verdict_vs_climatology": s.get("verdict"),
                  "n_scored": s.get("n", 0), "doc": _qdoc(k)}
    if not out:
        return None
    return {"id": "bt:levers", "version": BL_VERSION, "as_of_day": as_of_day, "questions": out,
            "rule": "Model-only probabilities (no host tokens). p_use = p_model where verdict_vs_climatology is "
                    "`better`, else the PIT climatology. Context for the debate, never a substitute for the series "
                    "direction target; never pool questions into one Brier."}


def main(argv=None) -> int:
    try:
        from .export_role_expertise import LISBON, resolve_root
        from .load import CACHE
    except ImportError:
        from scripts.historical_sim.export_role_expertise import LISBON, resolve_root  # type: ignore
        from scripts.historical_sim.load import CACHE  # type: ignore
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="lived")
    ap.add_argument("--through", default=None)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--no-rw", action="store_true")
    ap.add_argument("--full", action="store_true",
                    help="also score every question through the end of the corpus (live-relevant; not for lived bots)")
    a = ap.parse_args(argv)
    root = resolve_root(a.root)
    hi = a.through
    if hi is None:
        try:
            hi = json.loads((root / "state.json").read_text(encoding="utf-8")).get("last_day")
        except (OSError, ValueError):
            hi = None
    res = run(Path(a.cache or CACHE), root, hi, rw=not a.no_rw, full_sample=a.full)
    meta = {"schema": "hist_sim_brier_levers/1", "version": BL_VERSION, "root": str(root), "through": hi,
            "generated_at_lisbon": datetime.now(LISBON).strftime("%Y-%m-%d %H:%M %Z"),
            "hyper": {"window": WINDOW, "lr": LR, "l2": L2, "min_clim": MIN_CLIM, "pool_eta": POOL_ETA,
                      "pool_gamma": POOL_GAMMA, "gate_window": GATE_WINDOW, "gate_min": GATE_MIN, "gate_t": GATE_T,
                      "aci_gamma": ACI_GAMMA, "band_q": BAND_Q}}
    md = render_md(res, meta)
    if a.write:
        out = root / "backtest"
        out.mkdir(parents=True, exist_ok=True)
        for name, text in (("brier_levers.json", json.dumps({**meta, **res}, indent=1, sort_keys=True) + "\n"),
                           ("BRIER_LEVERS.md", md + "\n")):
            tmp = out / (name + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, out / name)
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
