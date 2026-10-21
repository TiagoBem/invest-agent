"""Competing-theory views per asset (D-097). Each perspective returns a score in [-1, +1] (or None = no licensed data),
a one-line reason in pt-PT, the data date, and the INTERNAL evidence status of that theory in our own registry
(most theories were rejected in our pre-registered tests: the report must say so). Scores are opinions/estimates,
never facts; the report keeps them labelled [E]/[O].

Perspectives: momentum (12-1m), trend (price vs 10-month average), value, carry, macro regime, flows (speculator
positioning change), positioning-contrarian (crowding), sentiment proxy (realised-volatility regime), fundamentals
(SEC revenue-surprise breadth, US equities only), short-term contrarian (1-month reversal)."""
from __future__ import annotations

import json, math
from datetime import date
from pathlib import Path
from statistics import fmean, pstdev

ROOT = Path(__file__).resolve().parents[2]
THEORY_TESTS = {  # our own pre-registered evidence for each theory (registry ids)
    "momentum": ["H-MOMM", "H-J4", "H-R1R", "H-F1R", "H-J2-usa"], "trend": ["H-ETF-TREND", "H-CRY-TREND-BTC", "H-CRY-TREND-ETH", "H-R2R", "H-COTEQ5-usa"],
    "value": ["H-J7", "H-F5R"], "carry": ["H-F2R", "H-R3R", "H-B2-sahm_ok"], "macro": ["H-R5R", "H-B2-unemp_not_rising"],
    "flows": ["H-COT2-fx", "H-COT2-rates", "H-COT2-commodity", "H-COTEQ2-usa"], "crowding": ["H-COT1-fx", "H-COTEQ1-usa", "H-COTEQ3-usa"],
    "sentiment": [], "fundamentals": ["H-SURM", "H-SF2-OLS"], "reversal": ["H-REVM", "H-F3R", "H-R4R"],
}
NAMES_PT = {"momentum": "Momentum 12-1m", "trend": "Tendência (média 10 meses)", "value": "Valor", "carry": "Carry",
            "macro": "Regime macro", "flows": "Fluxos (posicionamento a mudar)", "crowding": "Posicionamento extremo (contrário)",
            "sentiment": "Sentimento (proxy: regime de volatilidade)", "fundamentals": "Fundamentais (surpresas de receita SEC)",
            "reversal": "Contrário de curto prazo (1 mês)"}


def registry_status(base=ROOT / "studies/hypotheses/registry.jsonl"):
    v = {}
    for line in open(base):
        e = json.loads(line)
        if e["record_type"] == "verdict":
            v[e["hypothesis_id"]] = e["verdict"]
    return v


def theory_evidence(theory, verdicts):
    ids = THEORY_TESTS.get(theory, [])
    got = [(i, verdicts.get(i)) for i in ids if verdicts.get(i)]
    if not got:
        return "não testada por nós"
    sup = [i for i, v in got if str(v).lower().startswith("supported")]
    return (f"suportada em desenvolvimento ({', '.join(sup)})" if sup
            else f"rejeitada nos nossos testes ({', '.join(i for i, _ in got)})")


def _clip(x, a=1.0):
    return max(-a, min(a, x))


def monthly_returns(series):
    return [(series[i][0], series[i][1] / series[i - 1][1] - 1) for i in range(1, len(series)) if series[i - 1][1] > 0]


def price_views(mseries, ann_vol_floor=0.05):
    """mseries: [(date, price)] monthly (last point may be an intra-month 'latest'). -> dict of perspective results."""
    out = {}
    if len(mseries) < 13:
        return out
    # month-end gaps (e.g. IEX days not yet built) would silently turn 12-1 momentum into 14-1 etc.: refuse instead
    ym = [int(d[:4]) * 12 + int(d[5:7]) for d, _ in mseries[-37:]]
    if any(b - a != 1 for a, b in zip(ym, ym[1:])):
        return {"_gap": True}
    rets = monthly_returns(mseries)
    rv = [r for _, r in rets[-36:]]
    vol = max(ann_vol_floor, pstdev(rv) * math.sqrt(12)) if len(rv) > 6 else None
    last_d, last_p = mseries[-1]
    p_1, p_12 = mseries[-2][1], mseries[-13][1]
    r12_1 = p_1 / p_12 - 1
    out["momentum"] = (_clip(r12_1 / vol) if vol else None,
                       f"retorno 12→1 meses {r12_1:+.1%} (vol anual {vol:.0%})" if vol else "n/d", last_d)
    sma10 = fmean(p for _, p in mseries[-10:])
    out["trend"] = (1.0 if last_p > sma10 else -1.0, f"preço {last_p / sma10 - 1:+.1%} vs média de 10 meses", last_d)
    r1 = last_p / p_1 - 1
    out["reversal"] = (_clip(-r1 / (vol / math.sqrt(12))) * 0.5 if vol else None, f"último mês {r1:+.1%} (contrário: aposta na reversão)", last_d)
    if len(rv) >= 24:
        recent = pstdev([r for _, r in rets[-3:]]) * math.sqrt(12) if len(rets) >= 3 else None
        if recent is not None and vol:
            ratio = recent / vol
            out["sentiment"] = (_clip((ratio - 1.0)) * 0.5, f"vol 3m/vol 3a = {ratio:.2f} (medo alto = contrário positivo)", last_d)
    out["_vol"] = vol
    out["_r1"] = r1
    out["_r12_1"] = r12_1
    out["_last"] = (last_d, last_p)
    return out


def cot_views(rows, cat, w=156):
    """Weekly COT rows for one market (sorted). flows = 4-week change in net/OI (follow); crowding = -z(3y)/2 (fade)."""
    from ..cot import indicators as I
    x = I.series(rows, cat)
    if len(x) < w or x[-1] is None:
        return {}
    win = [v for v in x[-w:] if v is not None]
    m, s = fmean(win), pstdev(win)
    z = (x[-1] - m) / s if s else 0.0
    ch = x[-1] - x[-5] if x[-5] is not None else 0.0
    last = rows[-1]
    return {"flows": (_clip(ch / (s or 1) * 2), f"{cat}: líquido/OI {x[-1]:+.1%}, variação 4 semanas {ch:+.1%}", last["as_of"]),
            "crowding": (_clip(-z / 2), f"{cat}: z-score 3 anos {z:+.2f} (extremo = contrário)", last["as_of"]),
            "_available_utc": last.get("available_utc")}


def consensus(views):
    sc = [(k, v[0]) for k, v in views.items() if not k.startswith("_") and v and v[0] is not None]
    if not sc:
        return {"score": None, "bulls": 0, "bears": 0, "neutral": 0, "n": 0, "dispersion": None}
    vals = [s for _, s in sc]
    return {"score": fmean(vals), "bulls": sum(s > 0.15 for s in vals), "bears": sum(s < -0.15 for s in vals),
            "neutral": sum(abs(s) <= 0.15 for s in vals), "n": len(vals), "dispersion": pstdev(vals) if len(vals) > 1 else 0.0,
            "most_bull": max(sc, key=lambda t: t[1])[0], "most_bear": min(sc, key=lambda t: t[1])[0]}
