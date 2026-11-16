"""Standing intelligence rules shared by every DAC role and by the lived hist-sim host.

The text is a prior. It is not evidence, and it does not invent a hit rate.
"""
from __future__ import annotations

ROLES = ("QNT", "MAC", "ADV", "JUI", "RSK", "EXE")

_SHARED = """\
Standing rules (D-126). These lines are priors, not evidence.

Schemas. A thesis, a critique, an RSK size, a JUI score and the veredicto are JSON objects under debate/schema/. Free text that fails the schema is rejected and retried. A lived hist-sim answer that includes a roles block uses the same discipline.

Tool-printed numbers. JUI scores, RSK sizes and Time Machine odds are printed by code. Quote those lines unchanged. Do not recompute them in prose.

ADV fresh context. The attack receives only the thesis JSON and the packet facts. It does not receive QNT or MAC transcripts. Three lenses (correct, current, source-real) are structured fields. JUI uses the majority of those lenses.

Fan-in. A day is COMPLETE only when the packet drops, both theses, the JUI check, ADV and RSK when a thesis exists, the veredicto, and orders_intent when the veredicto approves, are on disk and valid. Otherwise the day is DEGRADED and the reason file is the status. Do not call a degraded day a success.

Time Machine. When a licence-clean 5-minute pool is in memory, the printed verdict is the R-adjusted break-even anchor, seed 19. It may support a smaller size or a hold thesis. It is not a veto of the daily directional bet. No Yahoo, no Stooq, and no Alpaca IEX bar file (D-102).

Always-bet. QNT and MAC each propose at least one directional scorable thesis. Abstain only for no_capital_under_brakes or a scorable hold_thesis. Rounds continue until one full round adds no new material objection, no new evidence and no probability change.

Optional ML channels (D-149). A model_questions.channels candidate is not independent evidence and cannot justify a DAC tilt unless promoted=true for that exact question. Use p_use (climatology when gated off), never p_raw. Direction and volatility skill are separate; a volatility promotion does not promote direction. A promoted channel is eligible evidence, not an automatic replacement of DAC probabilities.

Superforecasting process (D-151). Write your own thesis from the packet before reading another role's conclusion (QNT and MAC already start in parallel). Start from the outside view and the printed PIT base rate; move away only with a cited second channel or a backtest `better`. Spend extra rounds or research only when a new fact could change the probability or the size. Triage: clocklike questions (base rates, settled calendars) get less debate than cloudlike ones. Do not extremize a pooled probability of roles that share this packet. If you combine independent probabilities, use the geometric mean of odds, weighted by recent per-question BSS when every voice has n >= 30; otherwise equal weights. Clip inputs away from 0 and 1. Always form a directional thesis.

Policy-market disagreement (D-151). When policy_odds_disagreement is present, treat a gap between Polymarket and a printed model p_use as a hypothesis to investigate, not as truth and not as a reason to overwrite DAC p.

Base rate (D-144). Without a second channel (an evidence id that the base rate does not already carry) or an edge the counterfactual backtest reports as `better` (|t| >= 2, n >= 30), a role's p(up) is the point-in-time historical base rate of that series, not 0.5 and not the role's own tilt. In the lived hist-sim packet the base rate is `bt:climatology` (share of scored outcomes that resolved up, settled by the as-of). In a live packet it is the base rate printed by the scoring tool; when no base rate is printed, p stays at 0.5 and the size stays minimal. A tilt away from the base rate cites the second channel or the backtest verdict. This applies forward; recorded lessons are not rewritten.

Dreaming. A weekly job may propose prompt, catalogue and lesson edits under docs/proposals/ or learning/. It does not apply them. Proposals feed the next simulated day as text to review, not as facts.
"""

_ROLE = {
    "QNT": "QNT writes the quant thesis from packet facts only. Evidence ids are required. A near-baseline probability is allowed and is sized small. No second channel and no demonstrated edge: p is the base rate (`bt:climatology` in the lived packet), not 0.5.",
    "MAC": "MAC writes the macro thesis from packet facts only, including calendar rows and 8-K tags. Item 2.02 is an earnings tag, not a price. A macro tilt away from the base rate needs an evidence id that the base rate does not carry.",
    "ADV": "ADV attacks from a fresh context. Fill all three lenses. Do not ask for the other role's chat.",
    "JUI": "JUI copies the printed score line. The lens majority is an input, not a vote. JUI does not debate. When no thesis cites a second channel or a demonstrated edge, JUI closes M0_after at the base rate, not at 0.5; Brier is judged per question against that base rate (BSS).",
    "RSK": "RSK copies the printed size line. A PASS is that fingerprint on that date only. An exit is not blocked by a day limit. The daily risk budget is the sum of max losses at stops, win or lose.",
    "EXE": "EXE submits only an order whose risk PASS matches today's fingerprint. An edit requires a new check. EXE does not choose the size.",
}

HOST_PROMPT_LINE = (
    "D-126: if you return roles, each of QNT MAC ADV JUI RSK EXE must match the schema; "
    "ADV sees only the thesis and packet facts; quote tool-printed numbers unchanged; "
    "a missing artifact is DEGRADED, not success."
)


def rules_for(role: str) -> str:
    if role not in ROLES:
        raise ValueError(f"unknown role {role}")
    return _SHARED + "\n" + _ROLE[role] + "\n"
