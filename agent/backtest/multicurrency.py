"""Multi-currency portfolio simulation (wrapper; the single-currency simulator.run is unchanged).

Instruments priced in local currencies are converted to the investor's BASE currency inside a new point-in-time
store, then the unchanged next-bar simulator runs on base-currency prices. FX is point in time:

  base_price(inst, t) = local_price(inst, t) / fx(ccy per base) where the FX observation is the latest one whose
  observation date <= t AND whose publication_time <= the local price's publication_time (the conversion cannot
  know a rate that was not yet published when the price was). publication_time of the derived value = the later
  of the two inputs. Rates older than `max_fx_age_days` are refused (StaleFX), never silently carried.

Derived prices are Observation(kind='model_estimate', model_version='fx_convert/1', inputs=(price key, fx key)).
Attribution splits each holding-period base return into local-price return and currency return:
  1 + r_base = (1 + r_local) * (fx_prev / fx_now)."""
from dataclasses import dataclass, replace
from datetime import date

from ..core.pit import PointInTimeStore
from . import simulator
from .fx import StaleFX

MODEL = "fx_convert/1"


@dataclass
class MultiCurrencyResult:
    sim: simulator.SimResult
    base: str
    currency_of: dict
    fx_used: dict              # (inst, date) -> {"fx_date", "rate", "fx_published"}
    attribution: list          # per day: {inst: {"local", "fx", "base"}}
    exposure: list             # per day: {ccy: weight}


def _fx_history(store: PointInTimeStore, sid: str, field: str):
    out = []
    for (s, f, ot), versions in store._by_key.items():
        if s == sid and f == field:
            for p, o in versions:
                out.append((ot[:10], p, o))
    out.sort(key=lambda x: (x[0], x[1]))
    return out


def _rate_for(hist, t_date: str, by_pub, max_age):
    best = None
    for d, p, o in hist:
        if d <= t_date and p <= by_pub and o.value is not None:
            if best is None or (d, p) >= (best[0], best[1]):
                best = (d, p, o)
    if best is None:
        raise StaleFX(f"no FX published by {by_pub.isoformat()} for date <= {t_date}")
    age = (date.fromisoformat(t_date) - date.fromisoformat(best[0])).days
    if age > max_age:
        raise StaleFX(f"latest usable FX {best[0]} is {age} days older than {t_date}")
    return best


def to_base_store(prices: PointInTimeStore, fx: PointInTimeStore, currency_of: dict, base: str, fx_series: dict,
                  price_field: str = "close", fx_field: str = "ecb_reference_rate", max_fx_age_days: int = 4):
    """fx_series: {ccy: series_id} quoted as ccy per 1 base (ECB convention with base EUR: FX:EURUSD = USD per EUR).
    Returns (PointInTimeStore of base-currency prices, fx_used)."""
    out, used = PointInTimeStore(), {}
    hists = {c: _fx_history(fx, s, fx_field) for c, s in fx_series.items()}
    for (sid, fld, ot), versions in prices._by_key.items():
        if fld != price_field or sid not in currency_of:
            continue
        ccy = currency_of[sid]
        for p, o in versions:
            if ccy == base:
                out.add(o)
                continue
            if ccy not in hists:
                raise StaleFX(f"no FX series configured for {ccy}")
            d, fp, fo = _rate_for(hists[ccy], ot[:10], p, max_fx_age_days)
            pub = max(p, fp)
            out.add(replace(o, value=o.value / fo.value, unit=f"{base}", currency=base, kind="model_estimate",
                            model_version=MODEL, inputs=(o.key, fo.key), publication_time=pub.isoformat(),
                            transformations=o.transformations + (f"{ccy}->{base} at {d} rate {fo.value}",)))
            used[(sid, ot[:10])] = {"fx_date": d, "rate": fo.value, "fx_published": fp.isoformat()}
    return out, used


def run(prices: PointInTimeStore, fx: PointInTimeStore, currency_of: dict, base: str, fx_series: dict,
        calendar: list, strategy, cost_model, price_field: str = "close", max_fx_age_days: int = 4, **kw) -> MultiCurrencyResult:
    """Strategy receives a view of BASE-currency prices (model_estimate observations)."""
    instruments = list(currency_of)
    store, used = to_base_store(prices, fx, currency_of, base, fx_series, price_field, max_fx_age_days=max_fx_age_days)
    sim = simulator.run(store, calendar, instruments, strategy, cost_model, price_field=price_field, **kw)
    attribution, exposure = [], []
    for k in range(1, len(calendar)):
        t0, t1 = calendar[k - 1], calendar[k]
        day = {}
        for i in instruments:
            lp0 = prices.view(t0).get(i, price_field, t0).value
            lp1 = prices.view(t1).get(i, price_field, t1).value
            if currency_of[i] == base:
                f = 1.0
            else:
                f = used[(i, t0[:10])]["rate"] / used[(i, t1[:10])]["rate"]
            rl = lp1 / lp0 - 1
            day[i] = {"local": rl, "fx": f - 1, "base": (1 + rl) * f - 1}
        attribution.append(day)
        w = sim.weights[k]
        ex = {}
        for i in instruments:
            ex[currency_of[i]] = ex.get(currency_of[i], 0.0) + w.get(i, 0.0)
        ex[base] = ex.get(base, 0.0) + (1 - sum(w.values()))          # cash is held in base currency
        exposure.append(ex)
    return MultiCurrencyResult(sim, base, dict(currency_of), used, attribution, exposure)
