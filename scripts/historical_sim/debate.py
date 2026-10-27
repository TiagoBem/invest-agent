"""Monthly short debate slot. Fail closed when no LLM provider is configured.

Protocol (only if a provider returns): blind probability, one challenger, judge, compare
to M0 (the deterministic probability already on the packet). A 2026 model that answers
is flagged parametric_leakage_risk because it can know the future. This module never
writes a fabricated transcript.
"""
from __future__ import annotations

import statistics
import time

from agent.agents.providers import NullProvider, ProviderError

PROMPT = (
    "Use ONLY the JSON packet. Do not use knowledge of events after as_of. "
    "Return JSON: {blind_p_up, challenger, judge_p_up, note}. "
    "blind_p_up is your probability the next JKP US market excess month is positive, "
    "stated before the challenger. M0 is the packet's deterministic p_up; do not treat it as truth."
)


class DebateScheduler:
    def __init__(self):
        self.cadence = "monthly"
        self.latencies: list[float] = []
        self.blocked = False
        self.reason = None
        self.completed = 0
        self.switches: list[dict] = []

    def due(self, as_of_date, prev_date, shock: bool) -> str | None:
        if self.blocked:
            return None
        month_changed = prev_date is None or (as_of_date.year, as_of_date.month) != (prev_date.year, prev_date.month)
        if self.cadence == "monthly" and month_changed:
            return "monthly"
        if self.cadence == "quarterly" and month_changed and as_of_date.month in (1, 4, 7, 10):
            return "quarterly"
        if self.cadence == "quarterly" and shock:
            return "shock"
        return None

    def observe(self, seconds: float, ok: bool):
        self.latencies.append(float(seconds))
        if not ok:
            self.blocked = True
            self.reason = "no_provider"
            self.cadence = "blocked_no_provider"
            self.switches.append({"to": "blocked_no_provider", "after_attempts": len(self.latencies)})
            return
        self.completed += 1
        if (self.cadence == "monthly" and len(self.latencies) >= 12
                and statistics.median(self.latencies) > 60):
            self.cadence = "quarterly"
            self.switches.append({"to": "quarterly", "after_attempts": len(self.latencies),
                                  "median_s": statistics.median(self.latencies),
                                  "reason": "first_12_months_over_60s"})


def attempt(packet: dict, provider=None, budget_s: float = 60.0) -> dict:
    provider = provider or NullProvider()
    # The request carries the agent packet only. No corpus, no future settlements.
    req = {
        "role": "hist_sim_debate",
        "spec_version": "hist-sim-2026-10-27",
        "prompt_version": "blind-p-challenger-judge-m0",
        "prompt": PROMPT,
        "packet": packet,
        "attempt": 1,
        "previous_errors": [],
    }
    t0 = time.monotonic()
    try:
        out = provider.complete(req)
    except ProviderError as e:
        return {"status": "unavailable", "reason": getattr(e, "reason", "provider_unavailable"),
                "seconds": time.monotonic() - t0, "parametric_leakage_risk": False, "budget_s": budget_s}
    seconds = time.monotonic() - t0
    return {"status": "ok", "seconds": seconds, "over_budget": seconds > budget_s,
            "parametric_leakage_risk": True, "output": out.get("output"),
            "provenance": out.get("provenance"), "budget_s": budget_s}
