"""20-day realised-volatility questions (D-181): rows, PIT online forecasts, open tail for live registration.

Question `<s>_vol_20d`, s in {ust10y, eurusd, ust2y, us2s10s, usdjpy}: y = 1 iff the realised variance of the next
20 daily changes (sum of squares; log changes for eurusd / usdjpy, level changes for the yields and the 10y-2y spread)
exceeds the median of the trailing 250 20-day realised variances whose windows end on or before the made-day
(>= 100 needed). Learner = the production vol learner (`brier_levers.walk`, online logistic with offset
logit(PIT climatology)) on x = [log(20 sd_ewma^2 / m_20), log(rv_20,last / m_20) / 3]. This is exactly the PROD arm
of plan E1-HARVOL-2026-11-23 (D-179) for H = 20 (asserted in tests), plus an open tail (newest rows, y None) that a
live registration needs. Uses brier_levers helpers read-only; no hist-sim file is edited.

Sources: US Treasury par yields (ust10y, ust2y, spread) and ECB euro reference rates (eurusd, usdjpy) -- the same
cache files and refresh path as the D-148 / D-153 vol_5d questions, so settlement uses the same labels.
"""
from __future__ import annotations

import math

H = 20
SERIES = {"ust10y": False, "eurusd": True, "ust2y": False, "us2s10s": False, "usdjpy": True}  # name -> log changes
SOURCE_SERIES = {"ust10y": "ust10y", "eurusd": "eurusd", "ust2y": "ust2y", "us2s10s": "ust2y", "usdjpy": "usdjpy"}
DOC = ("next 20-day realized variance > trailing-250 median of 20-day realized variance (D-181; production vol "
       "learner features at H = 20)")
NAIVE = (1,)  # persistence reference (last 20-day RV vs threshold), as vol_5d


def _bl():
    from scripts.historical_sim import brier_levers as bl
    return bl


def question(series: str) -> str:
    return f"{series}_vol_{H}d"


def series_pts(corpus: dict, series: str) -> list[tuple[str, float]] | None:
    if series == "us2s10s":
        if not corpus.get("ust10y") or not corpus.get("ust2y"):
            return None
        d2 = dict(corpus["ust2y"])
        return [(o, v - d2[o]) for o, v in corpus["ust10y"] if o in d2]
    return corpus.get(series)


def rows(pts: list[tuple[str, float]], logret: bool, h: int = H, open_tail: bool = False) -> list[dict]:
    """Rows sorted by made. Features use observations <= made only; closed rows equal E1 PROD rows."""
    bl = _bl()
    obs = [o for o, _ in pts]
    v = [x for _, x in pts]
    if len(v) < bl.WINDOW + 72:
        return []
    ch = bl._chg(v, logret)  # ch[k] ends at obs[k+1]
    rv = [sum(x * x for x in ch[k - h + 1:k + 1]) for k in range(h - 1, len(ch))]  # rv[k-h+1] ends at obs[k+1]
    out = []
    for t in range(bl.WINDOW + 70, len(v)):
        done = t + h < len(v)
        if not done and not open_tail:
            break
        k = t - 1
        r = rv[max(0, k - (h - 1) - bl.WINDOW + 1):k - (h - 1) + 1]
        if len(r) < 100:
            continue
        m = sorted(r)[len(r) // 2] + 1e-18
        sd = bl._ewma_sd(ch, k)
        x = [math.log(h * sd * sd / m), math.log(rv[k - h + 1] / m + 1e-6) / 3.0]
        if done:
            fut = sum(x2 * x2 for x2 in ch[t:t + h])
            out.append({"made": obs[t], "settle": obs[t + h], "x": x, "y": 1 if fut > m else 0})
        else:
            out.append({"made": obs[t], "settle": None, "x": x, "y": None})
    return out


def forecasts(corpus: dict, open_tail: bool = False, series: tuple[str, ...] | None = None) -> dict[str, list[dict]]:
    """question -> walked PIT forecasts (rows with p, clim, naive). A failing series is skipped, never raises."""
    bl = _bl()
    out = {}
    for s in series or tuple(SERIES):
        try:
            pts = series_pts(corpus, s)
            if not pts:
                continue
            rr = rows(pts, SERIES[s], H, open_tail=open_tail)
            if rr:
                out[question(s)] = bl.walk(rr, len(rr[0]["x"]), NAIVE)
        except (KeyError, ValueError, IndexError, ZeroDivisionError, TypeError):
            continue
    return out
