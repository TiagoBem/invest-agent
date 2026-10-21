"""Build the multi-perspective board for the attention universe from cached, licence-cleared data (no network)."""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean

from . import market_data as MD, perspectives as PV

COT_MAP = {"SPY": ("tff_fut", "13874A", "lev_money"), "QQQ": ("tff_fut", "209742", "lev_money"), "IWM": ("tff_fut", "239742", "lev_money"),
           "EFA": ("tff_fut", "244041", "lev_money"), "EEM": ("tff_fut", "244042", "lev_money"), "TLT": ("tff_fut", "020601", "lev_money"),
           "IEF": ("tff_fut", "043602", "lev_money"), "GLD": ("disagg_fut", "088691", "m_money"), "USO": ("disagg_fut", "067651", "m_money"),
           "BTCUSDT": ("tff_fut", "133741", "lev_money"), "ETHUSDT": ("tff_fut", "146021", "lev_money"), "EURUSD": ("tff_fut", "099741", "lev_money")}


def _macro():
    from ..hypotheses import macro_bls as MB, data_v2 as V, data as D1
    b = MB.load()
    clean = lambda d: sorted((k, v) for k, v in d.items() if v is not None)  # noqa: E731  (BLS gaps, e.g. Oct 2025 shutdown)
    un, cpi, core = clean(b.get("LNS14000000", {})), clean(b.get("CUUR0000SA0", {})), clean(b.get("CUUR0000SA0L1E", {}))
    out = {"asof_bls": un[-1][0] if un else None}
    if len(un) >= 15:
        u3 = fmean(v for _, v in un[-3:]); umin = min(fmean(v for _, v in un[i - 3:i]) for i in range(len(un) - 12, len(un)))
        out["sahm"] = u3 - umin
    def yoy(s, k=0):
        if len(s) < 14 + k:
            return None
        d, v = s[-1 - k]
        prev = dict(s).get(f"{int(d[:4]) - 1}{d[4:]}")      # same month a year earlier (gaps-safe)
        return v / prev - 1 if prev else None
    out["cpi_yoy"], out["cpi_yoy_3m_ago"] = yoy(cpi), yoy(cpi, 3)
    out["core_yoy"] = yoy(core)
    tr = V.load_treasury_all()["daily"]
    d10 = max(tr["10Yr"]); out["asof_treasury"] = d10
    out["y10"], out["y3m"] = tr["10Yr"][d10], tr["3Mo"].get(d10)
    pol = D1.load_policy()["monthly"]
    lm = max(pol["US"]); out["asof_bis"] = lm
    out["pol_us"], out["pol_xm"] = pol["US"].get(lm), pol["XM"].get(max(pol["XM"]))
    return out


def _sur_breadth(days_back=92):
    from ..studies import px_monthly as M
    ser = M.sur_series()
    today = date.today().isoformat(); start = (date.today() - timedelta(days_back)).isoformat()
    vals = [v for k, s in ser.items() for d, v in s if start < d <= today]
    if len(vals) < 50:
        return None
    pos = sum(v > 0 for v in vals) / len(vals)
    return {"n": len(vals), "share_positive": pos, "median": sorted(vals)[len(vals) // 2]}


def _cot(code_map):
    from ..cot import store
    out = {}
    cache = {}
    for a, (rep, code, cat) in code_map.items():
        if rep not in cache:
            cache[rep] = defaultdict(list)
            for r in store.load(rep):
                cache[rep][r["code"]].append(r)
        rows = sorted(cache[rep].get(code, []), key=lambda r: r["as_of"])
        if rows:
            out[a] = PV.cot_views(rows, cat)
    return out


def board():
    verdicts = PV.registry_status()
    etf, iex_latest = MD.iex_monthly()
    crypto_d = MD.binance_daily()
    crypto = {s: MD.to_monthly(v) for s, v in crypto_d.items()}
    eur, eur_prov = MD.ecb_eurusd()
    eur_m = MD.to_monthly(eur)
    macro = _macro()
    sur = _sur_breadth()
    cot = _cot(COT_MAP)
    assets, gaps = {}, []
    universe = [(s, *MD.ETFS[s][:2], etf.get(s, [])) for s in MD.ETFS] + [(s, *MD.CRYPTO[s], crypto.get(s, [])) for s in MD.CRYPTO] + [("EURUSD", "fx", "Euro vs dólar", eur_m)]
    for sym, cls, name, ms in universe:
        v = PV.price_views(ms)
        if not v or v.get("_gap"):
            gaps.append(sym)
            continue
        v.update({k: x for k, x in cot.get(sym, {}).items() if not k.startswith("_")})
        # macro regime
        sahm, cpi, cpi3 = macro.get("sahm"), macro.get("cpi_yoy"), macro.get("cpi_yoy_3m_ago")
        rising_u = sahm is not None and sahm >= 0.3
        infl_up = cpi is not None and cpi3 is not None and cpi > cpi3
        md = macro.get("asof_bls")
        txt = f"desemprego {'a subir' if rising_u else 'estável'} (Sahm {sahm:+.2f}pp), inflação {cpi:.1%} {'a subir' if infl_up else 'a descer'}" if sahm is not None and cpi is not None else "n/d"
        if cls in ("equity", "crypto") or sym == "USO":
            v["macro"] = ((-0.5 if rising_u else 0.5) - (0.25 if infl_up and cpi and cpi > 0.04 else 0), txt, md)
        elif cls == "rates":
            v["macro"] = ((0.5 if rising_u else 0) + (-0.5 if infl_up else 0.5), txt, md)
        elif sym == "GLD":
            v["macro"] = ((0.5 if infl_up else -0.25) + (0.25 if rising_u else 0), txt, md)
        # carry / value
        y10, y3m, core = macro.get("y10"), macro.get("y3m"), macro.get("core_yoy")
        if cls == "rates" and y10 is not None and y3m is not None:
            v["carry"] = (PV._clip((y10 - y3m) / 1.5), f"curva 10a-3m {y10 - y3m:+.2f}pp", macro["asof_treasury"])
            if core is not None:
                real = y10 - 100 * core
                v["value"] = (PV._clip((real - 1.0) / 1.5), f"taxa real 10a ≈ {real:+.2f}% (10a {y10:.2f}% − inflação core {core:.1%})", macro["asof_treasury"])
        if sym == "EURUSD" and macro.get("pol_xm") is not None and macro.get("pol_us") is not None:
            diff = macro["pol_xm"] - macro["pol_us"]
            v["carry"] = (PV._clip(diff / 0.02), f"juro BCE − Fed {100 * diff:+.2f}pp (carry a favor de quem rende mais)", macro["asof_bis"])
        if sym == "GLD" and macro.get("pol_us") is not None:
            v["carry"] = (-PV._clip(macro["pol_us"] / 0.05) * 0.5, f"ouro não rende juro; custo de oportunidade {100 * macro['pol_us']:.2f}%", macro["asof_bis"])
        if sym in ("SPY", "QQQ", "IWM") and sur:
            v["fundamentals"] = (PV._clip((sur["share_positive"] - 0.5) * 4), f"{sur['share_positive']:.0%} de {sur['n']} empresas com surpresa de receita positiva (90 dias)", date.today().isoformat())
        cons = PV.consensus(v)
        assets[sym] = {"class": cls, "name": name, "views": {k: x for k, x in v.items() if not k.startswith("_")}, "vol": v.get("_vol"),
                       "r1": v.get("_r1"), "r12_1": v.get("_r12_1"), "last": v.get("_last"), "consensus": cons,
                       "evidence": {k: PV.theory_evidence(k, verdicts) for k in v if not k.startswith("_")}}
    meta = {"iex_latest_day": iex_latest, "crypto_latest": {s: (v[-1][0] if v else None) for s, v in crypto_d.items()},
            "ecb_latest": eur[-1][0] if eur else None, "macro": macro, "sur_breadth": sur,
            "cot_latest": max((r.get("flows", (None, None, ""))[2] for r in cot.values() if r), default=None)}
    meta["price_gaps"] = gaps
    return assets, meta
