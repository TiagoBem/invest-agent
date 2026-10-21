"""Batch CAL/NT (21 Oct 2026, ~01:55 Lisbon). Registered before any result: H-CAL1 (10-K/A flag for F1/F2 interval
calibration, 3 trials) and H-NT2 (NT late-filing notices vs F1-M3 errors, 2 trials; supersedes the blocked H-NT spec,
which stays in the registry unchanged)."""
from .spec import HypothesisSpec as H

CAL = H("H-CAL1", 1, "equity", "Group-specific residual quantiles for firms with a prior 10-K/A (restatement proxy; firm-type uncertainty flag "
        "from the H-RST red team) give better-calibrated and sharper 80% intervals than pooled quantiles", "F1: 1 fiscal year; F2: 1 quarter",
        ("SEC filers with F1 / F2 rows",), "interval at the forecast origin (10-K / 10-Q filing)", "outcome at next filing",
        ("flag is a firm type, may proxy size", "group sizes small in early years"), {"note": "accuracy only"},
        ("mean interval score (alpha 0.2) not lower", "Holm(3) year-clustered one-sided p >= 0.05", "flagged-group coverage error not reduced in >= 2/3 of years"),
        ("sec_edgar companyfacts bulk 2026-10-20", "F1 rows", "F2 quarterly facts"), "pooled_quantiles",
        {"target": ["F1-rev", "F1-eps", "F2-rev"]}, "cal_flag", "strict", notes="agent/studies/interval_flag.py; vault origins >= 2024 untouched")
NT2 = H("H-NT2", 1, "equity", "Firms filing NT 10-K/NT 10-Q in the 365 days before the origin have more negative F1-M3 forecast errors "
        "(outcome below forecast) — no prices", "1 fiscal year", ("SEC 10-K filers with F1 rows",), "at 10-K filing (NT filed strictly before)",
        "next 10-K", ("NT filers small/distressed (selection)", "missing outcomes for firms that stop filing (survivorship biases toward 0)"),
        {"note": "accuracy only"}, ("mean signed error NT - non-NT >= 0", "Holm(2) year-clustered one-sided p >= 0.05"),
        ("EDGAR full-index master.gz 2009Q1..2023Q4 (public)", "F1 rows"), "F1-M3", {"target": ["rev", "eps"]}, "nt_errors", "strict",
        notes="supersedes blocked H-NT (EDGAR index now fetched, 1 req / 2 s, declared UA)")
PLAN = {"plan_id": "CALNT-2026-10-21", "ids": ["H-CAL1", "H-NT2"], "trials": 5,
        "doc": "agent/studies/interval_flag.py and agent/studies/nt_filings.py docstrings",
        "red_team": "scripts/nt_redteam.py for any passing H-NT2 target (size deciles, placebo NT after outcome); H-CAL1 coverage by year reported"}
