"""Pre-registered (20 Oct 2026) SEC corporate-event return tests — BLOCKED until a licensed stock-price source exists.
Event datasets are built now (agent/studies/sec_events.py) with point-in-time availability; nothing here can run."""
from .spec import HypothesisSpec as H

BLOCK = ("licensed point-in-time daily stock prices incl. delisted returns (none allowed today: Tiingo/Yahoo/Stooq/FMP/Polygon blocked, AV technical-tests-only)",)
C = {"bps_per_unit_turnover": 25, "stress_bps": 50, "basis": "single-stock spread+impact, small/mid caps"}
INV = ("abnormal return vs size/book-to-market matched benchmark <= 0 after costs", "Romano-Wolf p >= 0.05 across the event family")
DATA = ("sec_edgar insider transactions data sets 2006q1..2026q3 (derived counts only)", "sec_edgar companyfacts 2026-10-20", "PRICES: blocked")


def _e(i, thesis, entry, exitr, horizon, grid, notes=""):
    return H(i, 1, "equity", thesis, horizon, ("US common stocks with SEC filings",), entry, exitr,
             ("small-cap illiquidity", "survivorship without delisted returns", "event clustering in time"), C, INV, DATA,
             "size_bm_matched", grid, "", "strict", "blocked", BLOCK, notes)


EVENTS = [
    _e("H-EV1", "Insider purchase clusters (>=2 officer/director open-market buy filings within 30 days) predict positive abnormal returns "
       "(Lakonishok & Lee 2001; Cohen, Malloy & Pomorski 2012)", "buy at the open after availability (filing date + 1 day)",
       "hold fixed horizon", "1, 3, 6 months", {"horizon_m": [1, 3, 6]}),
    _e("H-EV2", "Heavy insider net selling predicts weaker abnormal returns (weaker literature evidence; expected small)",
       "short/underweight after availability", "fixed horizon", "3, 6 months", {"horizon_m": [3, 6]}),
    _e("H-EV3", "High buyback intensity (top quintile repurchases/assets in the latest 10-K) predicts positive abnormal returns "
       "(Ikenberry, Lakonishok & Vermaelen 1995)", "form portfolio at 10-K filing + 1 day", "hold 12 months", "12 months", {"quantile": [5]}),
    _e("H-EV4", "High net share issuance / dilution (top quintile ln shares ratio) predicts negative abnormal returns (Pontiff & Woodgate 2008)",
       "form portfolio at 10-K filing + 1 day", "hold 12 months", "12 months", {"quantile": [5]},
       notes="Factor-level version already testable via JKP themes; firm-level needs prices"),
    _e("H-EV5", "Firms whose F1-M3 forecast of revenue growth is in the top quintile outperform (fundamental forecast -> return)",
       "form at 10-K filing + 1 day", "hold 12 months", "12 months", {"quantile": [5]},
       notes="Uses study F1 model M3 (fit only on outcomes filed before the formation date)"),
]
