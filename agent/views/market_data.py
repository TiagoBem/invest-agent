"""Assemble licence-cleared market series for the multi-perspective layer and the paper ledger (D-095..D-097).
Every series carries its source, licence decision and last observation date, so the report can label live vs cached."""
from __future__ import annotations

import gzip, json
from collections import defaultdict
from datetime import date
from pathlib import Path

from ..prices import iex_hist

ETFS = {  # IEX-traded US ETFs used as liquid PROXIES (EU retail would use UCITS equivalents for real money)
    "SPY": ("equity", "Ações EUA (S&P 500)", "CSPX/VUAA"), "QQQ": ("equity", "Nasdaq-100", "EQQQ/CNDX"),
    "IWM": ("equity", "Small caps EUA (Russell 2000)", "R2US"), "EFA": ("equity", "Desenvolvidos ex-EUA", "IWDA (parcial)/SMEA"),
    "VGK": ("equity", "Europa", "MEUD/VEUR"), "EEM": ("equity", "Emergentes", "EIMI"),
    "TLT": ("rates", "Obrigações do Tesouro EUA 20+ anos", "IDTL/DTLA"), "IEF": ("rates", "Tesouro EUA 7-10 anos", "IBTM/CBU0"),
    "GLD": ("commodity", "Ouro", "IGLN/SGLN"), "USO": ("commodity", "Petróleo WTI (futuros)", "ETC de crude (ex. CRUD)"),
}
CRYPTO = {"BTCUSDT": ("crypto", "Bitcoin"), "ETHUSDT": ("crypto", "Ether")}


def iex_monthly(symbols=tuple(ETFS)):
    """-> {sym: [(date, close)]} at IEX month-ends plus the latest cached day (marked)."""
    days = iex_hist.cached_days()
    me = {}
    for d in days:
        me[d[:7]] = d
    out = defaultdict(list)
    for d in sorted(me.values()):
        bars = iex_hist.load_day(d)
        for s in symbols:
            if s in bars:
                out[s].append((d, bars[s]["close"]))
    return dict(out), (max(days) if days else None)


def binance_daily(symbols=tuple(CRYPTO), offline=True):
    """Daily closes from cached Binance Vision archives (no network when offline=True)."""
    from ..adapters import binance_vision as B
    import io, zipfile
    out = {}
    for s in symbols:
        rows = {}
        for p in sorted((B.CACHE / "monthly/klines" / s / "1d").glob("*.zip")) + sorted((B.CACHE / "daily/klines" / s / "1d").glob("*.zip")):
            for r in B._rows(p.read_bytes()):
                rows[r["date"]] = r["close"]
        if not offline:
            for r in B.daily(s, start=max(rows)[:7] if rows else "2017-08"):
                rows[r["date"]] = r["close"]
        out[s] = sorted(rows.items())
    return out


def to_monthly(daily):
    m = {}
    for d, v in daily:
        m[d[:7]] = (d, v)
    return [m[k] for k in sorted(m)]


def fed_series(rel, name):
    from ..adapters import fed_ddp as F
    ps = sorted(F.CACHE.glob(f"{rel}_*.zip"))
    if not ps:
        return []
    s = F.parse(ps[-1], rel).get(name, {}).get("obs", {})
    return sorted(s.items())


def ecb_eurusd():
    from ..cot import prices as CP
    fx, prov = CP.fx_indices()
    return sorted(fx["099741"]["spot_px"].items()), prov
