"""Position sizing for the PAPER portfolio (D-093: <= 1/2 Kelly, -20 % drawdown brake; D-096: exploratory caps).

Kelly for a return stream with expected excess return mu and variance s^2 (continuous approximation): f* = mu / s^2.
Half-Kelly f = f*/2 keeps ~75 % of the growth rate with ~half the volatility, and is robust to an edge overestimated
by up to 2x (full Kelly with a 2x-overestimated edge has ZERO expected growth: MONEY_MACHINE_GAP_ANALYSIS §2).

Edges are shrunk before sizing:
  validated (grade A/B with a returns test): mu = the out-of-sample estimate x 0.5 (publication/decay haircut)
  exploratory (unvalidated views):           mu = consensus-implied Sharpe (|score| x 0.25, max 0.25) x vol x 0.5
  dev_supported (passed a pre-registered development gate + red team, holdout NOT opened):
                                             mu = development estimate x 0.5, cap 5 % NAV (D-096 amendment, 21 Oct)
Caps: validated <= 20 % NAV per position; dev_supported <= 5 %; exploratory <= 3 % NAV per position and <= 15 % NAV in total.
Drawdown brake: equity <= -20 % from the peak -> no new entries, existing positions scaled to 50 %;
                <= -30 % -> everything to cash until Tiago reviews."""
from __future__ import annotations

CAPS = {"validated": 0.20, "dev_supported": 0.05, "exploratory": 0.03}
CAP_NAMES_PT = {"validated": "validado", "dev_supported": "suportado só em desenvolvimento", "exploratory": "exploratório"}
EXPLORATORY_TOTAL = 0.15
BRAKE_DD, STOP_DD = -0.20, -0.30


def kelly_fraction(mu_ann: float, vol_ann: float) -> float:
    if vol_ann is None or vol_ann <= 0:
        return 0.0
    return mu_ann / vol_ann ** 2


def exploratory_edge(consensus_score: float, vol_ann: float) -> float:
    sr = min(0.25, abs(consensus_score) * 0.25)
    return 0.5 * sr * vol_ann * (1 if consensus_score >= 0 else -1)


def size(mu_ann: float, vol_ann: float, kind: str, drawdown: float = 0.0) -> dict:
    full = kelly_fraction(mu_ann, vol_ann)
    half = 0.5 * full
    cap = CAPS[kind]
    w = max(-cap, min(cap, half))
    note = []
    if abs(half) > cap:
        note.append(f"limitado pelo teto {CAP_NAMES_PT[kind]} de {cap:.0%}")
    if drawdown <= STOP_DD:
        w, note = 0.0, note + ["travão total (−30%): tudo em liquidez até revisão"]
    elif drawdown <= BRAKE_DD:
        w, note = w * 0.5, note + ["travão −20% ativo: tamanho a 50%"]
    return {"full_kelly": full, "half_kelly": half, "weight": w, "notes": note}


def scale_exploratory(weights: dict) -> dict:
    tot = sum(abs(w) for w in weights.values())
    if tot <= EXPLORATORY_TOTAL or tot == 0:
        return weights
    k = EXPLORATORY_TOTAL / tot
    return {a: w * k for a, w in weights.items()}
