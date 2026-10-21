"""Legally usable daily price proxies for COT markets (no FRED/Yahoo/Stooq/Tiingo/AV).

FX (ECB reference rates, 14:15 CET; AI use enabled per D-028): long-foreign-currency futures proxy in USD =
  spot USD per unit (USD/EUR divided by FOREIGN/EUR) x daily carry (i_foreign - i_USD) * days/360, BIS policy
  rates of the PREVIOUS month (lag 1), forward-filled when BIS has no target rate (JP 1999-2000, 2001-06, 2013-16:
  error <= ~0.25%/yr of carry). EUR futures: USD/EUR directly, carry i_XM - i_US.
Treasury futures (US Treasury daily par yields): YIELD-CHANGE PROXY, clearly not a futures price — daily excess return of a
  synthetic par bond at the tenor nearest the cheapest-to-deliver (2Y->2Y, 5Y->5Y, 10Y note->7Y, Bond->20Y),
  repriced at the next day's yield, minus the 3M bill.
Commodities (EIA daily spot, public domain): WTI Cushing and Henry Hub SPOT — a spot proxy; futures roll yield excluded."""
import hashlib, html, re
from collections import defaultdict
from datetime import date
from pathlib import Path

from ..adapters import ecb_fx
from ..hypotheses import data as D1, data_v2 as V
from ..snapshots import SnapshotStore
from ..studies import STUDIES_BASE

FX = {"099741": ("EUR", "XM"), "097741": ("JPY", "JP"), "096742": ("GBP", "GB"), "092741": ("CHF", "CH"),
      "090741": ("CAD", "CA"), "232741": ("AUD", "AU"), "112741": ("NZD", "NZ")}
UST = {"042601": "2Yr", "044601": "5Yr", "043602": "7Yr", "020601": "20Yr"}
UST_T = {"2Yr": 2.0, "5Yr": 5.0, "7Yr": 7.0, "20Yr": 20.0}
EIA = {"067651": "RWTCD.htm", "023651": "rngwhhdD.htm"}
EIA_DIR = Path("/workspace/data-cache/cftc/prices/eia/2026-10-21")
NAMES = {**{k: v[0] for k, v in FX.items()}, "042601": "UST2", "044601": "UST5", "043602": "UST10", "020601": "USTBOND",
         "067651": "WTI_spot", "023651": "HenryHub_spot"}
CLASS = {**{k: "fx" for k in FX}, **{k: "rates" for k in UST}, **{k: "commodity" for k in EIA}}


def _prev_month(d):
    y, m = int(d[:4]), int(d[5:7]) - 1
    return f"{y - (m == 0)}-{(m - 1) % 12 + 1:02d}"


def fx_indices():
    st = SnapshotStore(STUDIES_BASE)
    e = st.latest_ok("ecb_eurofxref:hist")
    q = defaultdict(dict)
    for o in ecb_fx.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]):
        q[o.series_id[-3:]][o.observation_time[:10]] = o.value
    pol = D1.load_policy()["monthly"]
    out = {}
    for code, (ccy, cc) in FX.items():
        ds = sorted(d for d in q["USD"] if (ccy == "EUR" or d in q[ccy]))
        idx, lvl, prev = {}, 1.0, None
        last = {}
        for d in ds:
            s = q["USD"][d] if ccy == "EUR" else q["USD"][d] / q[ccy][d]
            if prev is not None:
                pm = _prev_month(d)
                for c in (cc, "US"):                     # forward-fill: BIS has no JP target rate in QE periods
                    v = pol.get(c, {}).get(pm)
                    if v is not None:
                        last[c] = v
                if cc in last and "US" in last:
                    days = (date.fromisoformat(d) - date.fromisoformat(prev[0])).days
                    lvl *= s / prev[1] * (1 + (last[cc] - last["US"]) * days / 360)
                    idx[d] = lvl
            prev = (d, s)
        out[code] = {"index": idx, "spot_px": {d: (q["USD"][d] if ccy == "EUR" else q["USD"][d] / q[ccy][d]) for d in ds}}
    return out, {"ecb_snapshot": e["snapshot_id"]}


def ust_indices():
    tr = V.load_treasury_all()["daily"]
    out = {}
    for code, ten in UST.items():
        T = UST_T[ten]
        ds = sorted(set(tr[ten]) & set(tr["3Mo"]))
        idx, lvl = {}, 1.0
        for a, b in zip(ds, ds[1:]):
            dt = (date.fromisoformat(b) - date.fromisoformat(a)).days / 365.25
            y0, y1 = tr[ten][a], tr[ten][b]
            p1 = V.dirty_price(y1, y0, T - dt)
            lvl *= 1 + (p1 / 100 - 1) - tr["3Mo"][a] * dt
            idx[b] = lvl
        out[code] = {"index": idx, "yield": dict(tr[ten])}
    return out


_MON = {m: i + 1 for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}


def parse_eia(path):
    s = Path(path).read_text(errors="replace")
    out = {}
    for m in re.finditer(r"<td class='B6'>(.*?)</td>(.*?)</tr>", s, re.S):
        lab = html.unescape(m[1]).replace("\xa0", " ").strip()
        mm = re.match(r"(\d{4}) (\w{3})-\s*(\d+) to", lab)
        if not mm:
            continue
        vals = re.findall(r"<td class='B3'>(.*?)</td>", m[2])
        d0 = date(int(mm[1]), _MON[mm[2]], int(mm[3]))
        from datetime import timedelta
        for k, v in enumerate(vals[:5]):
            v = v.strip().replace(",", "")
            try:
                out[(d0 + timedelta(k)).isoformat()] = float(v)
            except ValueError:
                pass
    return out


def eia_indices():
    out, prov = {}, {}
    for code, f in EIA.items():
        p = EIA_DIR / f
        px = {d: v for d, v in parse_eia(p).items() if v > 0}     # WTI spot < 0 on 2020-04-20 dropped (documented)
        ds = sorted(px)
        out[code] = {"index": {d: px[d] / px[ds[0]] for d in ds}}
        prov[code] = {"file": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    return out, prov


def all_indices():
    fx, pfx = fx_indices()
    eia, peia = eia_indices()
    return {**fx, **ust_indices(), **eia}, {"fx": pfx, "eia": peia, "treasury": "studies us_treasury_par_yield snapshots"}
