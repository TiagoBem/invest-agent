"""Rates and FX snapshot from licence-cleared official sources (US Treasury par curve, ECB reference rates).

Outputs are ToolOutput-shaped dicts for a precomputed research context:
  T:rates:obs:<tenor>:<date>        observed par yield (us_treasury)
  T:rates:spread:<name>:<date>      derived spread (model-derived arithmetic)
  T:rates:chg:<tenor>:<window>      derived change vs the last observation on/before the window start
  T:fx:obs:<CCY>:<date>             observed ECB reference rate (CCY per EUR)
  T:fx:chg:<CCY>:<window>           derived relative change
Only observations whose publication_time <= cutoff are used (point in time)."""
from datetime import date, datetime, timedelta

from ..adapters import ecb_fx as ECB, treasury as TSY

TENOR_WORDS = {"1 Mo": "one-month", "3 Mo": "three-month", "6 Mo": "six-month", "1 Yr": "one-year", "2 Yr": "two-year",
               "5 Yr": "five-year", "10 Yr": "ten-year", "30 Yr": "thirty-year"}
FX = ["USD", "GBP", "JPY", "CHF"]
WINDOWS = {"1w": 7, "1m": 30}


def _avail(obs, cutoff):
    c = datetime.fromisoformat(cutoff)
    return [o for o in obs if o.value is not None and datetime.fromisoformat(o.publication_time) <= c]


def _last_on_or_before(series, day):
    c = [o for o in series if o.observation_time[:10] <= day]
    return c[-1] if c else None


def _out(oid, tool, label, value, unit, inputs, sources, available_at, null_reason=None, meta=None):
    return {"output_id": oid, "tool": tool, "label": label, "value": value, "unit": unit, "inputs": inputs,
            "sources": sources, "available_at": available_at, "null_reason": null_reason, "meta": meta or {}}


def rates_outputs(obs, cutoff) -> tuple[list, list]:
    av = _avail(obs, cutoff)
    by = {}
    for o in av:
        by.setdefault(o.series_id, []).append(o)
    for v in by.values():
        v.sort(key=lambda o: o.observation_time)
    outs, nulls = [], []
    latest = {}
    for tenor, word in TENOR_WORDS.items():
        s = by.get(TSY.series_id(tenor), [])
        if not s:
            nulls.append({"item": f"rates:{tenor}", "reason": "no published observation before cutoff"})
            continue
        o = s[-1]
        d = o.observation_time[:10]
        latest[tenor] = o
        outs.append(_out(f"T:rates:obs:{tenor.replace(' ', '')}:{d}", "rates", f"US Treasury par yield, {word} tenor ({d})",
                         o.value / 100, "decimal_pa", [f"{o.series_id}@{d}"], ["us_treasury"],
                         o.publication_time, meta={"snapshot_id": o.snapshot_id, "series": o.series_id}))
        for w, days in WINDOWS.items():
            start = (date.fromisoformat(d) - timedelta(days=days)).isoformat()
            p = _last_on_or_before(s, start)
            if p is None:
                nulls.append({"item": f"rates:{tenor}:chg:{w}", "reason": f"no observation on/before {start} in snapshot"})
                continue
            outs.append(_out(f"T:rates:chg:{tenor.replace(' ', '')}:{w}", "rates",
                             f"Change in {word} par yield over {'one week' if w == '1w' else 'one month'} (to {d}, from {p.observation_time[:10]})",
                             (o.value - p.value) / 100, "decimal_pa_change", [f"{o.series_id}@{d}", f"{p.series_id}@{p.observation_time[:10]}"],
                             ["us_treasury"], o.publication_time, meta={"formula": "yield_end - yield_start"}))
    for name, a, b, words in (("10y2y", "10 Yr", "2 Yr", "ten-year minus two-year"), ("10y3m", "10 Yr", "3 Mo", "ten-year minus three-month")):
        if a in latest and b in latest and latest[a].observation_time == latest[b].observation_time:
            d = latest[a].observation_time[:10]
            outs.append(_out(f"T:rates:spread:{name}:{d}", "rates", f"Curve spread, {words} ({d})",
                             (latest[a].value - latest[b].value) / 100, "decimal_pa", [f"{latest[a].series_id}@{d}", f"{latest[b].series_id}@{d}"],
                             ["us_treasury"], latest[a].publication_time, meta={"formula": f"{a} - {b}"}))
    return outs, nulls


def fx_outputs(obs, cutoff) -> tuple[list, list]:
    av = _avail(obs, cutoff)
    outs, nulls = [], []
    for cur in FX:
        s = sorted([o for o in av if o.series_id == f"FX:EUR{cur}"], key=lambda o: o.observation_time)
        if not s:
            nulls.append({"item": f"fx:{cur}", "reason": "no published ECB rate before cutoff"})
            continue
        o = s[-1]
        d = o.observation_time[:10]
        outs.append(_out(f"T:fx:obs:{cur}:{d}", "fx", f"ECB euro reference rate, {cur} per EUR ({d})", o.value, f"{cur}_per_EUR",
                         [f"{o.series_id}@{d}"], ["ecb_eurofxref"], o.publication_time, meta={"snapshot_id": o.snapshot_id}))
        for w, days in WINDOWS.items():
            start = (date.fromisoformat(d) - timedelta(days=days)).isoformat()
            p = _last_on_or_before(s, start)
            if p is None:
                nulls.append({"item": f"fx:{cur}:chg:{w}", "reason": f"no ECB rate on/before {start} in snapshot"})
                continue
            outs.append(_out(f"T:fx:chg:{cur}:{w}", "fx", f"Relative change of {cur} per EUR over {'one week' if w == '1w' else 'one month'} (to {d})",
                             o.value / p.value - 1, "ratio_change", [f"{o.series_id}@{d}", f"{p.series_id}@{p.observation_time[:10]}"],
                             ["ecb_eurofxref"], o.publication_time, meta={"formula": "rate_end / rate_start - 1"}))
    return outs, nulls


def parse_snapshots(st, rates_entry, fx_entry):
    r = TSY.parse(st.load_bytes(rates_entry), rates_entry["snapshot_id"], rates_entry["retrieved_at_utc"]) if rates_entry else []
    f = ECB.parse(st.load_bytes(fx_entry), fx_entry["snapshot_id"], fx_entry["retrieved_at_utc"]) if fx_entry else []
    return r, f
