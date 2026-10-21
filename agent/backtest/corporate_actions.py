"""Corporate actions for price series: splits and cash dividends (stdlib, fixture-tested).

Conventions: rows are UNADJUSTED closes [{date, close}] sorted by date. Actions:
  {"date": ex_date, "type": "split", "ratio": r}      r new shares per old share (2-for-1 -> 2.0; 1-for-10 -> 0.1)
  {"date": ex_date, "type": "dividend", "amount": d}  cash per share, in the price currency, paid to holders on ex_date-1
Total return on day t: (close_t * ratio_t + div_t * ratio_t) / close_{t-1} - 1, where ratio_t/div_t are the actions with
ex-date t (1 / 0 otherwise). Dividend amounts are per POST-split share when both fall on the same date.
No real corporate-action source is integrated yet: real-data use is blocked until prices AND actions are validated."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    date: str
    type: str
    value: float


def _norm(actions) -> dict:
    out = {}
    for a in actions:
        d = a["date"]
        s, dv = out.get(d, (1.0, 0.0))
        if a["type"] == "split":
            if not a["ratio"] > 0:
                raise ValueError(f"bad split ratio {a}")
            s *= a["ratio"]
        elif a["type"] == "dividend":
            if a["amount"] < 0:
                raise ValueError(f"negative dividend {a}")
            dv += a["amount"]
        else:
            raise ValueError(f"unknown action type {a['type']!r}")
        out[d] = (s, dv)
    return out


def total_returns(rows: list, actions: list) -> list:
    """-> [(date, total_return)] for rows[1:]."""
    acts = _norm(actions)
    dates = [r["date"] for r in rows]
    if dates != sorted(dates):
        raise ValueError("rows not sorted")
    unknown = set(acts) - set(dates)
    if unknown:
        raise ValueError(f"actions on dates without a price row: {sorted(unknown)}")
    out = []
    for prev, cur in zip(rows, rows[1:]):
        ratio, div = acts.get(cur["date"], (1.0, 0.0))
        out.append((cur["date"], (cur["close"] + div) * ratio / prev["close"] - 1))
    return out


def price_return_only(rows: list, actions: list) -> list:
    """Split-adjusted but dividend-excluded returns (what an index 'price return' measures)."""
    acts = {d: (s, 0.0) for d, (s, _) in _norm(actions).items()}
    out = []
    for prev, cur in zip(rows, rows[1:]):
        ratio, _ = acts.get(cur["date"], (1.0, 0.0))
        out.append((cur["date"], cur["close"] * ratio / prev["close"] - 1))
    return out


def back_adjusted(rows: list, actions: list) -> list:
    """Back-adjusted total-return price series ending at the last unadjusted close."""
    tr = total_returns(rows, actions)
    level = [rows[-1]["close"]]
    for _, r in reversed(tr):
        level.append(level[-1] / (1 + r))
    level.reverse()
    return [{"date": r["date"], "close": round(v, 10)} for r, v in zip(rows, level)]


def unexplained_jumps(rows: list, actions: list, threshold: float = 0.25) -> list:
    """Daily moves beyond +-threshold that no recorded action explains: a likely MISSING split/dividend record.
    These must be resolved (or justified) before a series can be marked validated."""
    return [(d, r) for d, r in total_returns(rows, actions) if abs(r) > threshold]
