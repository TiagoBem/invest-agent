"""Short competitive DAC debate + M0 metacognition for one as-of packet.

Two brains, same JSON contract:
  * rule_dac_v1  - deterministic role functions (QNT, MAC, ADV, RSK, JUI). Uses only the
                   packet. No model weights, so parametric_leakage_risk = False.
  * host         - a Grok Bot host session (or any LLM) answers through the
                   HostSessionProvider file queue (requests/ -> responses/). A 2026 model
                   can know the future, so every host answer is flagged
                   parametric_leakage_risk = True.

Contract of a debate response (per target series):
  {"targets": {S: {"m0_before": p, "m0_after": p, "weight": w, "scoreable": bool,
                   "roles": {ROLE: {"p": p, "why": str}}, "adv_attack": str}},
   "lesson": str, "brain": str, "parametric_leakage_risk": bool}
Probabilities are P(next print of S is above the last visible print).
"""
from __future__ import annotations

import math

ROLES = ("BASE", "QNT", "MAC")
CAP = 0.03  # exploratory half-Kelly cap, same as hist-sim weekly path


def _clip(p: float, lo: float = 0.05, hi: float = 0.95) -> float:
    return max(lo, min(hi, p))


def _z(values: list[float], lag: int) -> float | None:
    if len(values) < max(lag + 2, 25):
        return None
    diffs = [b - a for a, b in zip(values[:-1], values[1:])][-250:]
    mu = sum(diffs) / len(diffs)
    sd = math.sqrt(sum((d - mu) ** 2 for d in diffs) / max(1, len(diffs) - 1))
    if sd <= 0:
        return None
    return (values[-1] - values[-1 - lag]) / (sd * math.sqrt(lag))


def _base_rate(values: list[float]) -> float:
    diffs = [b - a for a, b in zip(values[:-1], values[1:])][-250:]
    ups = sum(1 for d in diffs if d > 0)
    return (ups + 1) / (len(diffs) + 2)


def _proposals(series: str, pk: dict) -> dict:
    t = pk["series"][series]
    vals = t["tail"]
    base = _base_rate(vals) if len(vals) > 2 else 0.5
    out = {"BASE": {"p": base, "why": f"trailing up-rate {base:.3f} over {min(250, max(0, len(vals) - 1))} prints"}}
    z20 = _z(vals, 20)
    if z20 is None:
        out["QNT"] = {"p": 0.5, "why": "abstain: <25 prints"}
    else:
        out["QNT"] = {"p": _clip(0.5 + 0.08 * math.tanh(z20)), "why": f"20-print momentum z={z20:+.2f}"}
    if series == "ust10y":
        z5 = _z(vals, 5)
        dcpi = pk.get("cpi_yoy_delta_3m")
        p = 0.5
        why = []
        if dcpi is not None:
            p += 0.03 if dcpi > 0 else -0.03
            why.append(f"CPI yoy 3m delta {dcpi:+.4f}")
        if z5 is not None:
            p -= 0.04 * math.tanh(z5)
            why.append(f"5-print reversion z={z5:+.2f}")
        out["MAC"] = {"p": _clip(p), "why": "; ".join(why) or "abstain: no macro"}
    elif series == "eurusd":
        u = pk["series"].get("ust10y", {}).get("tail") or []
        zu = _z(u, 20) if u else None
        if zu is None:
            out["MAC"] = {"p": 0.5, "why": "abstain: no US 10y"}
        else:
            out["MAC"] = {"p": _clip(0.5 - 0.06 * math.tanh(zu)),
                          "why": f"US 10y 20-print z={zu:+.2f} (higher US yields -> stronger USD)"}
    elif series == "us_mkt":
        mom = t.get("mom12")
        out["QNT"] = ({"p": 0.5, "why": "abstain: <12 months"} if mom is None else
                      {"p": _clip(0.5 + 0.08 * math.tanh(mom / 0.15)), "why": f"12m excess momentum {mom:+.3f}"})
        du = pk.get("ust10y_delta_63")
        out["MAC"] = ({"p": 0.5, "why": "abstain: no 10y"} if du is None else
                      {"p": _clip(0.5 - 0.04 * math.tanh(du / 0.5)), "why": f"10y 3m change {du:+.2f}pp (rising yields bearish)"})
    return out


def _adv(series: str, props: dict, stats: dict) -> tuple[dict, str]:
    """Adversary: shrink any role whose scored record shows no edge; flag regime breaks."""
    attacks = []
    adj = {}
    for r, v in props.items():
        s = stats.get(f"{series}:{r}") or {}
        n, hits, recent = s.get("n", 0), s.get("hits", 0), s.get("recent", [])
        if r == "BASE":
            adj[r] = v["p"]
            continue
        if n < 30:
            shrink = 0.5
            attacks.append(f"{r}: only {n} scored calls, half weight")
        else:
            h = hits / n
            z = (h - 0.5) / math.sqrt(0.25 / n)
            shrink = max(0.0, min(1.0, z / 2.0))
            if z < 1.0:
                attacks.append(f"{r}: hit {h:.3f} n={n} z={z:+.2f} no demonstrated edge")
        if len(recent) >= 20 and sum(recent[-20:]) / 20 < 0.40:
            shrink *= 0.5
            attacks.append(f"{r}: last-20 hit {sum(recent[-20:]) / 20:.2f} -> regime-break discount")
        adj[r] = 0.5 + shrink * (v["p"] - 0.5)
    return adj, "; ".join(attacks) or "no attack sustained"


def _jui(series: str, adj: dict, weights: dict) -> float:
    ws = {r: weights.get(f"{series}:{r}", 1.0) for r in adj}
    tot = sum(ws.values()) or 1.0
    return _clip(sum(ws[r] * adj[r] for r in adj) / tot)


def _rsk(p: float, drawdown: float) -> float:
    edge = p - 0.5
    if abs(edge) < 0.01:
        return 0.0
    w = max(-CAP, min(CAP, edge * 0.5))
    if drawdown < -0.10:
        w *= 0.5
    return w


def rule_debate(pk: dict, stats: dict, weights: dict) -> dict:
    targets = {}
    for s, t in pk["series"].items():
        if not t.get("predict"):
            continue
        props = _proposals(s, pk)
        adj, attack = _adv(s, props, stats)
        scoreable = bool(t.get("scoreable"))
        p_after = _jui(s, adj, weights) if scoreable else props["BASE"]["p"]
        targets[s] = {
            "m0_before": props["BASE"]["p"],
            "m0_after": p_after,
            "weight": _rsk(p_after, pk.get("drawdown", 0.0)) if scoreable else 0.0,
            "scoreable": scoreable,
            "jui": "scoreable: next print expected and settles on publication" if scoreable
                   else f"unscoreable: {t.get('why_unscoreable')}",
            "roles": {r: {"p": round(props[r]["p"], 4), "p_after_adv": round(adj[r], 4), "why": props[r]["why"]}
                      for r in props},
            "adv_attack": attack,
        }
    return {"targets": targets, "brain": "rule_dac_v1", "parametric_leakage_risk": False}
