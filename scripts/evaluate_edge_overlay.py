"""Counterfactual vol overlay (D-151).

Does not submit orders, does not write lived hist-sim state, and does not
change ACTUAL weights. Pass rows via Python; this CLI only documents the
contract.
"""
from agent.evaluation.edge_overlay import apply_overlay, vol_risk_budget

__all__ = ["apply_overlay", "vol_risk_budget"]


def main():
    print("evaluate_edge_overlay: shadow only; no orders and no lived writes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
