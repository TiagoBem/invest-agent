"""Per-name modelled execution cost (D-162).

D-100 assumed 10 bps for every US equity (5 bp fee/impact + a 5 bp half-spread). Real paper fills
from 28 Oct 2026 onward show that liquid ETFs often print inside that budget (SPY/QQQ even get
price improvement) while smaller or thinner names (KROS, WING, FICO, NVR, PEGA, INTA) print
21–49 bps of slippage vs the decision reference. A flat 10 bp model then fires a 2× alert on
ordinary fills and understates shadow cost / RSK sizing.

This module is pre-registered in docs/protocols/COST_MODEL_D162_PREREGISTRATION.json. It does
NOT fit a coefficient per symbol (n is 1–2 fills for most names). It uses, in order:

1. Live bid/ask when the caller already has a quote: cost = half-spread + IMPACT_BPS.
2. Dollar ADV buckets when ADV is supplied (not estimated here).
3. A published liquid-ETF list → 10 bps (same as D-100).
4. Otherwise a conservative 25 bp prior for unnamed single names.

Crypto stays at 15 bps (D-100). Outputs are clipped to [FLOOR_BPS, CAP_BPS]. The model is used
for shadow P&L, intent `modelled_cost_bps`, and exec-quality alerts (alert vs this expected
cost, not vs a flat 10 bps). It is not promoted as an edge and is not used to extremize p.
"""
from __future__ import annotations

# 5 bp fee/impact assumed in D-100 §1; kept, not re-fit.
IMPACT_BPS = 5.0
FLOOR_BPS = 5.0
CAP_BPS = 80.0
CRYPTO_BPS = 15.0
LIQUID_ETF_BPS = 10.0
SINGLE_NAME_PRIOR_BPS = 25.0  # pre-registered conservative prior when no quote/ADV

# Highly liquid vehicles where the D-100 10 bp budget has been observed to be enough (or generous).
# Membership is a published list, not a fit to the 53 paper fills.
LIQUID_ETFS = frozenset({
    "SPY", "VOO", "IVV", "SPLG", "QQQ", "QQQM", "IWM", "DIA", "VTI", "ITOT",
    "IEF", "TLT", "SHY", "BIL", "IEI", "GOVT", "TIP", "VGIT", "VGSH",
    "UUP", "FXE", "FXY", "UDN",
    "GLD", "IAU", "SLV", "USO", "UNG",
    "HYG", "LQD", "JNK", "VCIT", "VCSH",
    "XLF", "XLK", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE",
    "VXX", "UVXY", "SVXY",
})

# ADV buckets: half-spread prior in bps before adding IMPACT_BPS. Cut-points chosen as round
# dollar-volume orders of magnitude, not optimized on the paper sample.
ADV_HALF_SPREAD = (
    (1_000_000_000, 2.0),   # >= $1B
    (100_000_000, 5.0),     # >= $100M
    (20_000_000, 10.0),     # >= $20M
    (5_000_000, 20.0),      # >= $5M
    (0.0, 30.0),            # thinner
)


def _clip(bps: float) -> float:
    return round(min(CAP_BPS, max(FLOOR_BPS, float(bps))), 2)


def half_spread_bps(bid: float | None, ask: float | None) -> float | None:
    try:
        b, a = float(bid), float(ask)
    except (TypeError, ValueError):
        return None
    if not (a > b > 0):
        return None
    mid = (a + b) / 2.0
    return (a - b) / mid * 1e4 / 2.0


def adv_half_spread_bps(adv_usd: float | None) -> float | None:
    try:
        adv = float(adv_usd)
    except (TypeError, ValueError):
        return None
    if adv < 0:
        return None
    for cutoff, half in ADV_HALF_SPREAD:
        if adv >= cutoff:
            return half
    return ADV_HALF_SPREAD[-1][1]


def cost_bps(symbol: str, *, price: float | None = None, bid: float | None = None,
             ask: float | None = None, adv_usd: float | None = None,
             asset_class: str = "us_equity") -> float:
    """Modelled one-way execution cost in basis points."""
    if (asset_class or "us_equity") == "crypto":
        return CRYPTO_BPS
    hs = half_spread_bps(bid, ask)
    if hs is not None:
        return _clip(hs + IMPACT_BPS)
    hs = adv_half_spread_bps(adv_usd)
    if hs is not None:
        return _clip(hs + IMPACT_BPS)
    sym = (symbol or "").upper()
    if sym in LIQUID_ETFS:
        return LIQUID_ETF_BPS
    # price is accepted for the signature (callers have it) but is not used as a spread proxy:
    # high-priced names (FICO, NVR) printed wide slippage in the paper sample, so a price rule
    # would understate cost. The 25 bp prior is the published fallback.
    _ = price
    return SINGLE_NAME_PRIOR_BPS


def describe(symbol: str, **kwargs) -> dict:
    bps = cost_bps(symbol, **kwargs)
    hs = half_spread_bps(kwargs.get("bid"), kwargs.get("ask"))
    reason = "crypto" if kwargs.get("asset_class") == "crypto" else (
        "quote_half_spread" if hs is not None else
        "adv_bucket" if kwargs.get("adv_usd") is not None else
        "liquid_etf" if (symbol or "").upper() in LIQUID_ETFS else
        "single_name_prior")
    return {"symbol": (symbol or "").upper(), "cost_bps": bps, "reason": reason,
            "impact_bps": IMPACT_BPS}
