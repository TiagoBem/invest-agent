"""Batch COTEQ (21 Oct 2026, 01:45 Lisbon): COT positioning in equity-index futures vs JKP monthly market excess returns,
plus the pre-registered PENDING proposals H-AUC, H-NT, H-RST, H-GD1, H-F2REV (renamed from the proposal id H-F2R, which clashes with the 20 Oct FX-carry H-F2R). Registered BEFORE any equity-index COT signal
or result was computed (only coverage: contract codes/date ranges and the PIT smoke check, 0 violations, were inspected).
Large-trader direction is NOT assumed: contrarian and trend-following versions are both counted."""
from .spec import HypothesisSpec as H

MKT_CATS = {"usa": ["noncomm", "lev_money", "asset_mgr"], "jpn": ["noncomm"], "emerging": ["noncomm", "lev_money", "asset_mgr"]}
UNI = {"usa": ("S&P 500 futures (CME big + 0.2 x E-mini) positioning; JKP usa:mkt excess return",),
       "jpn": ("Nikkei 225 USD futures (CME 240741) positioning; JKP jpn:mkt",),
       "emerging": ("MSCI EM futures (ICE 244042, 2011+) positioning; JKP emerging:mkt",)}
COST = {"bps_per_unit_turnover": 2, "stress_bps": 6, "basis": "index futures, |delta weight|"}
DATA = ("cftc_cot legacy_fut + tff_fut vintage 2026-10-21_r2", "JKP Global Factor Data 2026-10-20 (CC BY-NC 4.0) <region>:mkt")
INV = ("walk-forward OOS mean net active <= 0 or CI90 lower <= 0", "Romano-Wolf adjusted p >= 0.05 (60 timing trials)",
       "deflated Sharpe < 0.95 (n_trials 63)", "alpha vs 12m price-momentum timing NW t <= 1.65", "an OOS half negative")
SPECS = [("COTEQ1", "contra", "Contrarian at extremes: category net/OI at a 3y percentile extreme (>= hi / <= 1-hi) -> fade (w = 1 -/+ 1)",
          lambda cats: {"cat": cats, "hi": [0.9, 0.8]}),
         ("COTEQ2", "trend", "Positioning flow: sign of the 4w/13w change in category net/OI -> follow (w = 1 +/- 1)",
          lambda cats: {"cat": cats, "n": [4, 13]}),
         ("COTEQ3", "zcontra", "Continuous contrarian: s = -clip(z/2) of category net/OI, 3y/5y window",
          lambda cats: {"cat": cats, "w": [3, 5]}),
         ("COTEQ4", "spread", "Real vs fast money (TFF): s = clip((z_asset_mgr - z_lev_money)/2) -> follow asset managers",
          lambda cats: {"cat": ["asset_mgr"], "w": [3, 5]}),
         ("COTEQ5", "momfilter", "COT filter on 12m price-momentum timing: go flat when the category is crowded in the momentum direction",
          lambda cats: {"cat": cats, "hi": [0.9, 0.8]}),
         ("COTEQ6", "vol", "Crowding predicts volatility: max |z3y| over categories adds to trailing 12m mean |r| for next-month |r|",
          lambda cats: {"model": ["ols_absvol_plus_absz"]})]


def specs():
    out = []
    for sid, sig, thesis, grid in SPECS:
        for mk, cats in MKT_CATS.items():
            if sid == "COTEQ4" and "asset_mgr" not in cats:
                continue
            g = grid(cats)
            inv = INV if sig != "vol" else ("relative MAE vs trailing-vol baseline >= 1", "Holm(3) year-clustered p >= 0.05", "better in < 2/3 of years")
            out.append(H(f"H-{sid}-{mk}", 1, "equity", thesis, "monthly decision at month end, 1-month holding", UNI[mk],
                         "weight 1+s on the market from the first trading day of month m+1", "rebalance monthly",
                         ("positioning public and possibly priced", "TFF only from 2010-12 (first publication)", "EM short sample"),
                         COST, inv, DATA, "buy_and_hold" if sig not in ("momfilter", "vol") else ("pmom12" if sig == "momfilter" else "trailing_absvol"),
                         g, f"coteq_{sig}", "strict", notes="agent/cot/equity.py; dev returns 2001-02..2023-12"))
    return out


PLAN = {"plan_id": "COTEQ-2026-10-21", "doc": "agent/cot/equity.py docstring (PIT, markets, returns)",
        "trials": "every grid point counted: 60 timing + 3 vol = 63", "baselines": "buy-and-hold (w=1), zero (w=0), 12m price-momentum timing",
        "active": "s_m * r_{m+1} - cost x |s_m - s_{m-1}| (active vs buy-and-hold); stress cost 6 bp",
        "walk_forward": "expanding train >= 60 months, test blocks 12 months, 1-month purge/embargo, grid point chosen by train Sharpe of net active",
        "mt": "Romano-Wolf over the 60 timing trials (full dev net active series, s=0 when no data; block 12); DSR n_trials 63",
        "gates": list(INV), "stability": "OOS halves; 2001-2011 / 2012-2023 full-sample; yearly rank IC of s vs r",
        "red_team": "scripts/cot_eq_redteam.py applies to every eligible hypothesis, else to the single best by WF OOS NW t: extra 1-month lag, "
                    "costs x3, block-shuffle placebo (12m blocks, 500 draws), per-category breakdown, subperiods",
        "holdout": "JKP months >= 2024-01 and COT 2024-10..2026-09 never built"}

PEND = ("pre-registered 21 Oct 2026; not yet run",)
PENDING = [
    H("H-AUC", 1, "rates_duration", "Weak Treasury auctions (bid-to-cover below its trailing 8-auction mean for the same term) are followed by "
      "higher par yields of that tenor over the next 5 business days (supply-absorption / dealer inventory)", "5 business days",
      ("US Treasury notes/bonds auctions 2Y,3Y,5Y,7Y,10Y,20Y,30Y",), "event at auction results release (~13:00 ET) -> yield change from that day's close",
      "5 business days later", ("tails need when-issued yields (not available) -> bid-to-cover proxy", "auction days cluster"), {"note": "yield change, no trading"},
      ("mean 5d yield change after weak auctions minus strong auctions <= 0", "date-clustered t <= 2", "sign differs between 2010-16 and 2017-23"),
      ("FiscalData auctions_query (public domain)", "Treasury par yield curve"), "unconditional_5d_change",
      {"btc_rule": ["below_trailing8_mean"]}, "auc_event", "strict", "active", (),
      notes="dev auctions 2010-01..2023-12; 2024+ untouched"),
    H("H-NT", 1, "equity", "Firms filing NT 10-K/NT 10-Q (late-filing notice) show worse subsequent fundamentals (next-year revenue growth / EPS change "
      "below F1-M3 forecasts) — no prices", "1 fiscal year", ("SEC filers with F1 rows",), "at the NT filing date", "next 10-K",
      ("NT filers are small/distressed (selection)",), {"note": "accuracy only"}, ("mean F1-M3 error of NT firms >= non-NT firms", "year-clustered t > -2"),
      ("EDGAR full-index form.gz (public)", "F1 rows"), "F1-M3", {"window": ["12m before origin"]}, "nt_errors", "strict", "blocked",
      ("EDGAR full-index download (~60 quarterly files) not yet fetched; deferred to keep the night job light",)),
    H("H-RST", 1, "equity", "Firms with prior 10-K/A amendments (restatement proxy) have larger F1-M3 absolute forecast errors (lower reporting quality)",
      "1 fiscal year", ("SEC 10-K filers with F1 rows",), "at 10-K filing (amendments filed before the origin only)", "next 10-K",
      ("10-K/A also filed for non-restatement reasons (Part III)",), {"note": "accuracy only"},
      ("mean |error| amended - not amended <= 0", "year-clustered one-sided p >= 0.05 (Holm over rev, eps)"),
      ("sec_edgar companyfacts bulk 2026-10-20 (10-K/A facts)", "F1 rows"), "not_amended", {"target": ["rev", "eps"]}, "rst_errors", "strict",
      notes="test years 2012-2023"),
    H("H-GD1", 1, "fx", "Spikes in GDELT metadata counts for central-bank / tariff themes predict higher EUR/USD absolute changes next week",
      "1 week", ("EUR/USD ECB reference rate",), "week end", "next week", ("GDELT coverage drift", "metadata only, no article text"),
      {"note": "volatility forecast"}, ("relative MAE vs trailing vol >= 1",), ("GDELT DOC API metadata", "ECB FX"), "trailing_vol",
      {"theme": ["central_bank", "tariff"]}, "gd_vol", "assumption", "blocked",
      ("event taxonomy and GDELT history depth not validated; daily-path GDELT unchanged during the test week (D-030)",)),
    H("H-F2REV", 1, "equity", "Revisions of the F2 next-quarter revenue forecast between consecutive filings predict the sign of the next 8-K 2.02 "
      "revenue surprise vs the F2 forecast", "1 quarter", ("SEC filers with 8-K 2.02",), "at each 10-Q", "next 8-K 2.02",
      ("8-K text parsing quality",), {"note": "accuracy only"}, ("hit rate <= 0.5",), ("SEC 8-K EX-99.1 via agent/collectors (WC2)", "F2"),
      "coin_flip", {"rule": ["revision_sign"]}, "f2r", "strict", "blocked",
      ("needs a historical 8-K 2.02 EX-99.1 panel; the WC2 collector covers live filings only; vault origins need Tiago",)),
]
PLAN_PENDING = {"plan_id": "PENDING-2026-10-21", "ids": [h.hypothesis_id for h in PENDING],
                "run_now": "H-AUC and H-RST (legal, cheap); H-NT, H-GD1, H-F2REV blocked with reasons"}
