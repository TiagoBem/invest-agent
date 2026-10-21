"""Current H-EV3M screen (buyback intensity, top decile) for the paper portfolio — PX1-A1 SUPPORTED-in-dev, red team
survived, holdout (2024-10..2026-09) NOT opened. Point in time: buyback from the latest original 10-K filed before the
screen date (px_monthly.corporate_pit, <= 460 days old), prices from IEX HIST on the screen date, same eligibility as the
study (CIK-mapped via Form 4 symbols, close >= $5, >= 20 IEX trades)."""
from ..prices import equity_panel as EP, iex_hist
from ..studies import px_monthly as M


def screen(day=None, q=10, min_px=5.0, min_trades=20):
    day = day or max(iex_hist.cached_days())
    prices = EP.load_prices([day])[day]
    sm = EP.SymbolMap()
    elig = {}
    for s, b in prices.items():
        k = sm.cik(s, day)
        if k and b["close"] >= min_px and b["trades"] >= min_trades:
            if k not in elig or b["trades"] > prices[elig[k]]["trades"]:
                elig[k] = s
    bb = M.corporate_pit([day], "buyback_to_assets")[day]
    pop = {k: v for k, v in bb.items() if k in elig}
    n = max(1, len(pop) // q)
    top = sorted(pop, key=lambda k: -pop[k])[:n]
    return {"day": day, "eligible": len(elig), "with_signal": len(pop), "quantile": q,
            "threshold": pop[top[-1]] if top else None,
            "members": [{"symbol": elig[k], "cik": k, "buyback_to_assets": pop[k], "price": prices[elig[k]]["close"]} for k in top]}


def basket_value(members, day=None):
    """EW index (entry = 100) of the stored members on `day`; missing names carry their entry price (counted)."""
    day = day or max(iex_hist.cached_days())
    px = iex_hist.load_day(day)
    rel, missing = [], 0
    for m in members:
        b = px.get(m["symbol"])
        if b and b["trades"] > 0:
            rel.append(b["close"] / m["price"])
        else:
            rel.append(1.0); missing += 1
    return {"day": day, "index": 100 * sum(rel) / len(rel) if rel else None, "missing": missing}
