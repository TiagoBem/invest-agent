"""Point-in-time universe membership (survivorship-bias control).

membership: {instrument: {"listed_from": ISO, "delisted_at": ISO | None}}.
universe(t) contains every instrument listed at t, INCLUDING ones that later delisted. A backtest that only
uses instruments still alive today has survivorship bias; check_no_survivorship() detects it."""
from datetime import datetime


def _d(s):
    return datetime.fromisoformat(s)


def universe(membership: dict, t: str) -> list[str]:
    tt = _d(t)
    return sorted(i for i, m in membership.items()
                  if _d(m["listed_from"]) <= tt and (m.get("delisted_at") is None or tt < _d(m["delisted_at"])))


def check_no_survivorship(used_by_date: dict, membership: dict) -> list[str]:
    """used_by_date: {t: [instruments the backtest considered at t]}. Violations: instruments used before listing
    or after delisting (look-ahead), and instruments alive at t that were left out (survivor selection)."""
    v = []
    for t, used in sorted(used_by_date.items()):
        alive = set(universe(membership, t))
        for i in sorted(set(used) - alive):
            v.append(f"{t}: {i} not listed at this date (look-ahead)")
        for i in sorted(alive - set(used)):
            v.append(f"{t}: {i} was listed but excluded (possible survivorship/selection bias)")
    return v
