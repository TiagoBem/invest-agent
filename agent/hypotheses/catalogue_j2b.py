"""Batch J2b (20 Oct 2026, after J1). POST-HOC-MOTIVATED, disclosed: J1 showed factor-momentum gains partly come from
dropping cost-killed themes (STR, seasonality) present in the EW benchmark. J2b re-tests factor momentum on the 11
low-cost themes against their EW portfolio (the question J1 cannot answer), plus a pre-specified volatility-managed
momentum test (Barroso & Santa-Clara 2015). Grids copied from J1 (lookback 1, 12); no other choices."""
from .catalogue_jkp import C_T, DATA, INVAL, UNI, REGIONS
from .jkp import THEMES
from .spec import HypothesisSpec as H

LOW = [t for t in THEMES if t not in ("short_term_reversal", "seasonality")]
J2B = [H(f"H-J2b-{r}", 1, "equity", f"Factor momentum ({r}) among the 11 low-cost themes beats their equal-weight portfolio",
         "monthly", UNI, "hold each theme (1/11) if trailing L-month return > 0", "drop it otherwise", ("post-hoc motivation (J1)",),
         C_T, INVAL, DATA, f"ew_lowcost:{r}", {"assets": [[f"{r}:{t}" for t in LOW]], "lookback": [1, 12]}, "jkp_factor_tsmom", "strict",
         notes="POST-HOC-MOTIVATED by J1; disclosed in report") for r in REGIONS]
J6 = [H(f"H-J6-{r}", 1, "equity", f"Volatility-managed momentum ({r}) beats static momentum (Barroso & Santa-Clara 2015)",
        "monthly", UNI, "momentum weight = sd120/sd12 (cap 2)", "rebalance monthly", ("leverage up to 2x", "monthly vol is a noisy proxy for daily"),
        C_T, INVAL, DATA, f"static:{r}:momentum", {"asset": [f"{r}:momentum"]}, "jkp_vol_managed", "strict") for r in REGIONS]
PLAN_J2B = {"plan_id": "J2B-2026-10-20", "references": "J1-2026-10-20", "disclosure": "J2b is post-hoc-motivated by the J1 timing caveat",
            "trials": "J2b 6, J6 3 (separate families)", "seal": "2023-12; holdout 2024-01..2025-12 never touched", "gates": "as J1 (RW p<0.05)"}
