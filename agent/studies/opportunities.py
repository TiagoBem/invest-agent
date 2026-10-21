"""Standalone 'opportunities' research note (NOT the daily routine). Deterministic, no LLM, no recommendations.

Combines what the system can actually measure tonight — US Treasury curve + rate scenarios on MODEL mandates,
ECB FX (incl. a real-data, point-in-time EUR-investor carry/FX attribution through the multi-currency simulator),
Eurostat/BIS macro, and the SEC fundamentals screen of a daily run — and states explicitly:
  (1) what can be evaluated, (2) what is missing, (3) which conclusions are possible and which are not.
Hard rules: every number comes from a pinned snapshot or a deterministic derivation shown in the note; no prices are
invented (there is no validated equity/bond/ETF price source); no buy/sell/hold, targets or sizing."""
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ..adapters import ecb_fx, treasury as T
from ..analytics import rates_scenarios as RS
from ..backtest import multicurrency as MC
from ..backtest.costs import CostModel
from ..core.observations import Observation
from ..core.pit import PointInTimeStore
from ..snapshots import SnapshotStore
from . import STUDIES_BASE, macro_data as MD

LIS = ZoneInfo("Europe/Lisbon")
FORBIDDEN = re.compile(r"\b(buy|sell|hold|overweight|underweight|price target|we recommend|you should|go long|go short)\b", re.I)


def fetch_fx(base: Path = STUDIES_BASE) -> dict:
    return SnapshotStore(base).fetch_and_store("ecb_eurofxref:hist90d", ecb_fx.URL_90D, "xml", attempts=2)


def _treasury(base):
    st = SnapshotStore(base)
    e = st.latest_ok("us_treasury_par_yield:2026")
    if not e:
        return None, []
    return e, [o for o in T.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]) if o.value is not None]


def _fx(base):
    st = SnapshotStore(base)
    e = st.latest_ok("ecb_eurofxref:hist90d")
    if not e:
        return None, []
    return e, ecb_fx.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"])


def usd_bill_in_eur(t_obs, fx_obs, days: int = 60) -> dict:
    """Real-data PIT demo: a EUR investor holds a USD 3-month bill accrual index (model estimate: accrues the prior
    day's 3M par yield, act/360) — through multicurrency.run. Returns base-currency return and its local/FX split."""
    y3 = {o.observation_time[:10]: o for o in t_obs if o.series_id == "UST:PAR:3Mo"}
    fxd = {o.observation_time[:10] for o in fx_obs if o.series_id == "FX:EURUSD"}
    dates = sorted(set(y3) & fxd)[-(days + 1):]
    if len(dates) < 10:
        return {"status": "unavailable", "reason": "fewer than 10 common Treasury/ECB dates"}
    from datetime import date
    idx, obs = 100.0, []
    for k in range(1, len(dates)):                   # index starts at 100 on dates[0]; first stored value uses y(dates[0])
        p, d = dates[k - 1], dates[k]
        idx *= 1 + y3[p].value / 100 * (date.fromisoformat(d) - date.fromisoformat(p)).days / 360
        t = f"{d}T21:00:00+00:00"
        obs.append(Observation("IDX:USD_TBILL3M", "close", idx, "index", "USD", "daily", t,
                               max(t, y3[p].publication_time, key=lambda s: datetime.fromisoformat(s)), t, None, "derived", None,
                               kind="model_estimate", model_version="tbill_accrual/1", inputs=(y3[p].key,)))
    cal = [o.observation_time for o in obs]
    res = MC.run(PointInTimeStore(obs), PointInTimeStore(fx_obs), {"IDX:USD_TBILL3M": "USD"}, "EUR", {"USD": "FX:EURUSD"},
                 cal, lambda v, t, w: {"IDX:USD_TBILL3M": 1.0} if t == cal[0] else None, CostModel())
    # invested from the first fill (cal[1]) to the end
    loc = obs[-1].value / obs[1].value - 1
    f0, f1 = res.fx_used[("IDX:USD_TBILL3M", dates[2])]["rate"], res.fx_used[("IDX:USD_TBILL3M", dates[-1])]["rate"]
    return {"status": "ok", "window": [dates[2], dates[-1]], "n_days": len(dates) - 3,
            "base_return": res.sim.equity[-1] / res.sim.equity[1] - 1, "local_return": loc,
            "fx_return": f0 / f1 - 1, "eurusd_start": f0, "eurusd_end": f1,
            "label": "realised, backward-looking, point in time (Treasury + ECB vintages); model accrual index, not a "
                     "tradable price; no costs, no hedging"}


def build(base: Path = STUDIES_BASE, daily_bundle: Path | None = None, cutoff: str | None = None) -> dict:
    cutoff = cutoff or datetime.now(LIS).isoformat(timespec="seconds")
    te, t_obs = _treasury(base)
    fe, fx_obs = _fx(base)
    L = MD.load(base)
    macro = MD.latest_values(L, cutoff)
    d = {"cutoff_lisbon": cutoff, "inputs": {}, "rates": None, "fx": None, "macro": macro, "macro_errors": L["errors"],
         "screen": None, "derived": {}}
    if t_obs:
        last = max(o.observation_time[:10] for o in t_obs)
        curve = {o.series_id.split(":")[-1]: o.value / 100 for o in t_obs if o.observation_time[:10] == last}
        d["rates"] = {"date": last, "curve": curve, "tenors": RS.tenor_metrics(curve), "mandates": RS.mandate_metrics(curve)}
        d["inputs"]["treasury"] = te["snapshot_id"]
    if fx_obs:
        last = max(o.observation_time[:10] for o in fx_obs)
        lv = {o.series_id: o.value for o in fx_obs if o.observation_time[:10] == last}
        first = min(o.observation_time[:10] for o in fx_obs)
        fv = {o.series_id: o.value for o in fx_obs if o.observation_time[:10] == first}
        d["fx"] = {"date": last, "first": first, "levels": {k: lv[k] for k in ("FX:EURUSD", "FX:EURGBP", "FX:EURJPY", "FX:EURCHF") if k in lv},
                   "change_window": {k: lv[k] / fv[k] - 1 for k in ("FX:EURUSD", "FX:EURGBP", "FX:EURJPY", "FX:EURCHF") if k in lv and k in fv}}
        d["inputs"]["ecb_fx"] = fe["snapshot_id"]
        if t_obs:
            d["fx"]["usd_bill_for_eur_investor"] = usd_bill_in_eur(t_obs, fx_obs)
    d["inputs"]["macro"] = L["snapshots"]
    g = lambda k: macro.get(k, {}).get("value")  # noqa: E731
    if g("BIS:CBPOL:D:XM") is not None and g("EUROSTAT:HICP:EA:TOTAL:RCH_A") is not None:
        d["derived"]["ea_expost_real_policy_rate"] = {
            "value": g("BIS:CBPOL:D:XM") - g("EUROSTAT:HICP:EA:TOTAL:RCH_A"), "unit": "pp",
            "formula": "BIS euro-area policy rate (deposit facility) − Eurostat HICP annual rate (latest month)",
            "caveat": "ex-post (backward-looking inflation); different dates: policy rate daily, HICP monthly"}
    if d["rates"] and g("BIS:CBPOL:D:US") is not None:
        c = d["rates"]["curve"]
        for t in ("3Mo", "2Yr", "10Yr"):
            if t in c:
                d["derived"][f"us_{t}_minus_policy"] = {"value": c[t] * 100 - g("BIS:CBPOL:D:US"), "unit": "pp",
                                                       "formula": f"Treasury {t} par yield − BIS US policy rate (mid-point of target range)"}
    if daily_bundle and Path(daily_bundle).exists():
        b = json.loads(Path(daily_bundle).read_text())
        rank = {o["output_id"]: o for o in b["tool_outputs"] if o["tool"] == "rank"}
        pos = sorted((o["value"], o["label"].split(":")[0], o["output_id"].split(":")[2]) for k, o in rank.items()
                     if k.endswith(":position") and o["value"] is not None)
        excl = next((e["content"]["excluded"] for e in b["evidence"] if e["evidence_id"] == "E:ranking:rule"), [])
        d["screen"] = {"bundle": str(daily_bundle), "as_of": b.get("as_of"), "ranked": [
            {"position": p, "name": n, "composite": rank.get(f"T:rank:{cik}:composite", {}).get("value")} for p, n, cik in pos],
            "excluded": excl}
    return d


def render(d: dict) -> str:
    f = lambda x, n=2: "n/a" if x is None else f"{x:.{n}f}"  # noqa: E731
    pct = lambda x, n=2: "n/a" if x is None else f"{100 * x:+.{n}f}%"  # noqa: E731
    L = [f"# Opportunities research note — what can be evaluated today ({d['cutoff_lisbon'][:10]})", "",
         f"Generated {d['cutoff_lisbon']} (Lisbon). Standalone study; not part of the daily routine; deterministic (no LLM).",
         "**This is not advice.** It contains no buy/sell/hold views, no price targets and no position sizes. Model "
         "mandates are generic and labelled; nothing is personalised (portfolio data is not connected). No price is "
         "invented: the system has no validated equity/ETF/bond price source, so no valuation or expected return is "
         "computed.", "", "## 1. Inputs (pinned snapshots)", ""]
    for k, v in d["inputs"].items():
        L.append(f"- {k}: `{v}`" if isinstance(v, str) else f"- {k}: " + ", ".join(f"{a} `{b}`" for a, b in sorted(v.items())))
    if d["macro_errors"]:
        L.append(f"- macro gaps: {'; '.join(d['macro_errors'])}")
    L += ["", "## 2. What can be evaluated", "", "### Rates (US Treasury par curve, CC0)"]
    r = d["rates"]
    if r:
        L += [f"Curve date {r['date']}. Scenario price changes are exact par-bond repricings for instantaneous shocks "
              "(not forecasts).", "", "| tenor | yield | mod. duration | +100bp | −100bp | 1y carry breakeven (bp) |", "|---|---|---|---|---|---|"]
        for t in ("3Mo", "2Yr", "5Yr", "10Yr", "30Yr"):
            m = r["tenors"].get(t)
            if m:
                s = m["scenario_price_change"]
                L.append(f"| {t} | {100 * m['yield']:.2f}% | {f(m['mod_duration'])} | {pct(s['parallel_up_100bp'])} | "
                         f"{pct(s['parallel_down_100bp'])} | {f(m['one_year_carry_breakeven_bp'], 0)} |")
        L += ["", "| model mandate (generic, labelled) | yield | duration | +100bp | bear steepener | bull flattener |", "|---|---|---|---|---|---|"]
        for mid, m in r["mandates"].items():
            if m["status"] == "ok":
                s = m["scenario_price_change"]
                L.append(f"| {m['label']} | {100 * m['yield']:.2f}% | {f(m['mod_duration'])} | {pct(s['parallel_up_100bp'])} | "
                         f"{pct(s['bear_steepener_10y_plus_50bp'])} | {pct(s['bull_flattener_long_minus_50bp'])} |")
    else:
        L.append("- unavailable (no Treasury snapshot)")
    L += ["", "### Policy rates, inflation, labour (BIS, Eurostat — terms cleared per series)", "",
          "| series | latest | period | vintage bound |", "|---|---|---|---|"]
    for k, v in d["macro"].items():
        L.append(f"| {k} | {f(v['value'], 3)} {v['unit']} | {v['period']} | {v['published_bound'][:16]} |")
    L.append("")
    for k, v in d["derived"].items():
        L.append(f"- derived `{k}` = {v['value']:+.3f} {v['unit']} — {v['formula']}" + (f" ({v['caveat']})" if v.get("caveat") else ""))
    fx = d["fx"]
    L += ["", "### FX (ECB reference rates, information only)"]
    if fx:
        L.append(f"Latest {fx['date']}; window change since {fx['first']} (quote per EUR; + = euro stronger): " +
                 ", ".join(f"EUR/{k[6:]} {fx['levels'][k]:.4f} ({pct(fx['change_window'].get(k))})" for k in fx["levels"]))
        u = fx.get("usd_bill_for_eur_investor", {})
        if u.get("status") == "ok":
            L += ["", f"Real-data multi-currency check (point in time, through the simulator): a EUR investor in a USD 3-month "
                  f"bill accrual index {u['window'][0]}→{u['window'][1]} ({u['n_days']} trading days): local (USD) "
                  f"{pct(u['local_return'], 3)}, currency {pct(u['fx_return'], 3)} (EURUSD {u['eurusd_start']:.4f}→"
                  f"{u['eurusd_end']:.4f}), in EUR {pct(u['base_return'], 3)}. {u['label']}."]
    else:
        L.append("- unavailable (no ECB snapshot)")
    s = d["screen"]
    L += ["", "### Equity fundamentals screen (SEC EDGAR, from the daily run's pinned bundle; read-only)"]
    if s:
        L.append(f"As of {s['as_of']}: {len(s['ranked'])} companies ranked by a direction-aware percentile composite of "
                 f"fundamentals; {len(s['excluded'])} excluded for missing metrics. Top of the ranking (reported fundamentals only; "
                 "a rank says nothing about price, valuation or future returns):")
        for x in s["ranked"][:8]:
            L.append(f"  {int(x['position'])}. {x['name']} (composite {f(x['composite'], 3)})")
    else:
        L.append("- unavailable (no daily bundle given)")
    L += ["", "## 3. What is missing", "",
          "- Validated market prices for equities, ETFs and bonds (Yahoo/Stooq/Nasdaq blocked; Alpha Vantage storage/AI/"
          "backtests blocked) → no valuation multiples, no expected returns, no equity backtests.",
          "- US inflation and labour data (FRED excluded; BLS not yet cleared) → no US real-rate estimate.",
          "- Market-implied policy paths (futures/OIS) and euro-area government yield curves → no 'priced-in' comparison.",
          "- Article content for news (GDELT is metadata only) and any event database → geopolitical effects not measurable.",
          "- Portfolio holdings, constraints, tax situation (not connected; personalisation blocked).",
          "- Forecast track record: pre-registered experiments are open; the retrospective direction study found no skill.",
          "", "## 4. Conclusions that are possible — and not", "",
          "Possible (measured, descriptive):",
          "- The shape of the US par curve today and the exact sensitivity of model mandates to stated rate shocks.",
          "- Where policy rates and the latest inflation/unemployment prints stand, and simple ex-post spreads between them.",
          "- How much of a EUR investor's recent USD-bill return came from the currency versus the yield (realised).",
          "- Which screened companies rank higher on reported fundamentals relative to each other.", "",
          "Not possible with current data:",
          "- Whether any asset is cheap or expensive, or any expected return (no validated prices).",
          "- Which rate scenario is more likely (no validated forecasting skill; no market-implied paths).",
          "- Whether a company's fundamental rank predicts returns (no price history to test it).",
          "- Anything about Tiago's own portfolio or suitability.", "",
          "Candidate questions to evaluate once data exists (not recommendations): rate sensitivity versus carry for the "
          "model mandates under pre-registered scenarios; FX-hedged versus unhedged USD exposure for a EUR base; whether "
          "fundamental-screen rank relates to subsequent returns (needs a licensed price history)."]
    md = "\n".join(L) + "\n"
    hits = FORBIDDEN.findall(md.replace("buy/sell/hold", ""))
    if hits:
        raise ValueError(f"note contains forbidden recommendation language: {hits}")
    return md
