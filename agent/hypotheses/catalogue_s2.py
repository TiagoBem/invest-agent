"""Batch S2 (21 Oct 2026): JKP replication & incremental-information tests, registered before computation.
J5  quality replication outside the US (independent of J1's USA quality result; post-2005 only).
J7  value outside the US post-2005 (J1 showed post-publication decay in USA/developed).
J8  spanning tests: does value / momentum / low-risk add alpha beyond quality + market? (incremental information)
Window 2005-01..2023-12 (panels sealed at 2023-12); holdout 2024-01..2025-12 never touched. Net of theme costs."""
from .catalogue_jkp import C_T, DATA, UNI
from .jkp import DEVELOPED
from .spec import HypothesisSpec as H

UNITS = ["emerging", "frontier", "dev_ex_us_ew", "jpn", "gbr", "deu", "fra", "can", "aus"]
DEV_EX_US = [c for c in DEVELOPED if c != "usa"]
INV = ("pooled developed-ex-US equal-weight country portfolio Newey-West t <= 2 or Romano-Wolf p >= 0.05",
       "fewer than 2/3 of units with positive post-2005 net mean")


def _h(i, thesis, theme):
    return H(i, 1, "equity", thesis, "monthly", UNI, f"hold the {theme} long-short theme portfolio", "static", ("paper portfolio", "overlap with J1 developed sample (non-US stocks, 2005-2023)"),
             C_T, INV, DATA, "cash", {"unit": UNITS}, f"static_{theme}", "strict", notes="independent replication units; frontier from 2007")


J5 = [_h("H-J5", "Quality premium (Asness, Frazzini & Pedersen QMJ) replicates outside the US after 2005, net of costs", "quality")]
J7 = [_h("H-J7", "Value premium survives outside the US after 2005, net of costs", "value")]
J8 = [H("H-J8", 1, "equity", "Value, momentum and low-risk each add alpha beyond quality + market (spanning regression)", "monthly", UNI,
        "n/a (spanning test)", "n/a", ("collinearity", "paper portfolios"), C_T,
        ("Holm-adjusted Newey-West alpha p >= 0.05",), DATA, "quality+mkt", {"region": ["usa", "world_ex_us", "emerging"], "theme": ["value", "momentum", "low_risk"]},
        "spanning", "strict")]
PLAN_S2 = {"plan_id": "S2-2026-10-21", "window": "2005-01..2023-12 (sealed at 2023-12); holdout 2024-01..2025-12 untouched",
           "trials": "J5 9, J7 9, J8 9", "gates": {"J5/J7": "dev_ex_us_ew NW t > 2 AND its RW p < 0.05 (family of 9) AND >= 6/9 units positive",
                                                  "J8": "Holm(9) NW alpha p < 0.05"},
           "note": "J5 is the replication requested after J1 USA quality +2.76%/yr; non-US stocks overlap J1's developed sample (disclosed)"}
