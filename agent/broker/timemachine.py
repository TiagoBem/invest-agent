"""Session-replay Monte Carlo before a tactical order (D-130).

The method is reimplemented from day-trader-skill (MIT, Jake Schincariol 2026):
a fixed seed, same-time-of-day resampling, stop before target when one bar
touches both, and a verdict from the R-adjusted break-even 1/(1+R).

The pool is whatever licence-clean sessions the caller already holds in
memory. This module does not fetch Yahoo or Stooq and does not write bars.
Alpaca IEX bars stay in memory only (D-102). IEX HIST daily files are not a
5-minute pool; a short pool degrades instead of inventing odds.

Default seed is 19. The same sessions, plan and seed reproduce the same
numbers. Agents quote verdict_lines verbatim.
"""
from __future__ import annotations

import argparse
import json
import random
import sys

SEED = 19
BARS_PER_SESSION = 78
MIN_SESSIONS = 20
WINDOW = 2
SESSION_OPEN_MIN = 9 * 60 + 30
BLOCKED_SOURCES = ("yahoo", "stooq")


def entry_bar_index(entry_time: str) -> int:
    """Index of the last closed 5-minute bar before entry_time (New York clock)."""
    raw = entry_time.strip().upper()
    am = raw.endswith("AM")
    pm = raw.endswith("PM")
    clock = raw.replace("AM", "").replace("PM", "").strip()
    hour_s, minute_s = clock.split(":")
    hour, minute = int(hour_s), int(minute_s)
    if am and hour == 12:
        hour = 0
    if pm and hour != 12:
        hour += 12
    minutes = hour * 60 + minute
    if minutes <= SESSION_OPEN_MIN:
        raise ValueError("entry time is not after the 09:30 open")
    opened = (minutes - SESSION_OPEN_MIN) // 5
    if opened < 1 or opened > BARS_PER_SESSION:
        raise ValueError("entry time is outside the regular session")
    return opened - 1


def _session_bars(session) -> list[dict] | None:
    bars = session.get("bars") if isinstance(session, dict) else session
    if not isinstance(bars, list) or len(bars) != BARS_PER_SESSION:
        return None
    cleaned = []
    for bar in bars:
        try:
            o, h, low, c = float(bar["o"]), float(bar["h"]), float(bar["l"]), float(bar["c"])
        except (KeyError, TypeError, ValueError):
            return None
        if min(o, h, low, c) <= 0 or h + 1e-12 < max(o, c) or low - 1e-12 > min(o, c):
            return None
        cleaned.append({"o": o, "h": h, "l": low, "c": c})
    return cleaned


def _ratios(bars: list[dict]) -> list[tuple[float, float, float, float]]:
    ratios = []
    prev = bars[0]["c"]
    for bar in bars[1:]:
        ratios.append((bar["o"] / prev, bar["h"] / prev, bar["l"] / prev, bar["c"] / prev))
        prev = bar["c"]
    return ratios


def _degraded(reason: str, **extra) -> dict:
    doc = {
        "ok": False,
        "degraded": True,
        "reason": reason,
        "seed": SEED,
        "verdict_lines": [],
        "source": "in-memory bars only; no Yahoo; no Stooq; no Alpaca IEX disk cache",
    }
    doc.update(extra)
    return doc


def load_pool(source: str | None = None, sessions=None) -> dict:
    """Accept an in-memory pool. Refuse Yahoo and Stooq by name. Never touch the disk."""
    if source:
        low = source.lower()
        for blocked in BLOCKED_SOURCES:
            if blocked in low:
                raise ValueError(f"refusing {blocked} as a price source")
    if sessions is None:
        return _degraded(
            "no in-memory 5-minute pool; IEX HIST stores daily bars only; "
            "Alpaca IEX bars are not written to disk (D-102)"
        )
    return {"ok": True, "degraded": False, "reason": None, "sessions": sessions}


def _pct(x: float) -> str:
    return f"{100.0 * x:.1f}"


def _verdict(target_first: float, stop_first: float, neither: float, avg_r: float, r_multiple: float) -> list[str]:
    hit = target_first + stop_first
    if hit <= 0:
        return ["No replay hit a side; no verdict."]
    win = target_first / hit
    breakeven = 1.0 / (1.0 + r_multiple)
    points = (win - breakeven) * 100.0
    mag = abs(points)
    toward_target = points >= 0
    if mag < 5:
        head = "Close to a coin flip" if abs(r_multiple - 1.0) < 1e-9 else "Close to break-even"
    elif mag < 15:
        head = "Leans toward the target" if toward_target else "Leans toward the stop"
    else:
        head = "Strongly toward the target" if toward_target else "Strongly toward the stop"
    lines = [f"{head}: target first {_pct(target_first)} % vs stop first {_pct(stop_first)} %."]
    if neither > 0.40:
        lines.append(
            f"{_pct(neither)} % of the replays hit neither by the close; the price at the close decides those."
        )
    if mag >= 5 and ((toward_target and avg_r < 0) or (not toward_target and avg_r > 0)):
        lines.append(f"Average R {avg_r:+.3f} points the other way.")
    return lines


def _history_one(bars: list[dict], entry_bar: int, risk_frac: float, reward_frac: float,
                 r_multiple: float, long: bool) -> tuple[str, float]:
    px0 = bars[entry_bar]["c"]
    if long:
        h_stop, h_target = px0 * (1.0 - risk_frac), px0 * (1.0 + reward_frac)
    else:
        h_stop, h_target = px0 * (1.0 + risk_frac), px0 * (1.0 - reward_frac)
    risk = abs(px0 - h_stop)
    for bar in bars[entry_bar + 1:]:
        if long:
            if bar["l"] <= h_stop:
                return "stop", -1.0
            if bar["h"] >= h_target:
                return "target", r_multiple
        else:
            if bar["h"] >= h_stop:
                return "stop", -1.0
            if bar["l"] <= h_target:
                return "target", r_multiple
    close_px = bars[-1]["c"]
    if risk == 0:
        return "neither", 0.0
    rr = (close_px - px0) / risk if long else (px0 - close_px) / risk
    return "neither", rr


def run(symbol: str, entry: float, stop: float, target: float, entry_time: str, sessions,
        *, r: float | None = None, seed: int = SEED, replays: int = 10000, window: int = WINDOW,
        long: bool = True, as_of: str | None = None) -> dict:
    """Replay the plan. Returns JSON. verdict_lines are the lines agents must repeat."""
    entry, stop, target = float(entry), float(stop), float(target)
    if long and not (stop < entry < target):
        return _degraded("plan does not make sense for a long: need stop < entry < target", symbol=symbol)
    if not long and not (target < entry < stop):
        return _degraded("plan does not make sense for a short: need target < entry < stop", symbol=symbol)
    try:
        entry_bar = entry_bar_index(entry_time)
    except (ValueError, AttributeError) as exc:
        return _degraded(str(exc), symbol=symbol)
    r_multiple = float(r) if r is not None else abs(target - entry) / abs(entry - stop)
    if r_multiple <= 0:
        return _degraded("R must be positive", symbol=symbol)
    pool = []
    for session in sessions or []:
        if isinstance(session, dict) and as_of and str(session.get("date") or "") >= as_of:
            continue
        bars = _session_bars(session)
        if bars is not None:
            pool.append(bars)
    if len(pool) < MIN_SESSIONS:
        return _degraded(
            f"pool has {len(pool)} full sessions; {MIN_SESSIONS} are required; odds were not invented",
            symbol=symbol, sessions=len(pool),
        )
    ratio_pool = [_ratios(bars) for bars in pool]
    risk_frac = abs(entry - stop) / entry
    reward_frac = abs(target - entry) / entry
    hist_r = []
    hist_counts = {"target": 0, "stop": 0, "neither": 0}
    for bars in pool:
        kind, rr = _history_one(bars, entry_bar, risk_frac, reward_frac, r_multiple, long)
        hist_counts[kind] += 1
        hist_r.append(rr)
    rng = random.Random(seed)
    counts = {"target": 0, "stop": 0, "neither": 0}
    closes = []
    rs = []
    greens = 0
    start_index = entry_bar + 1
    n_steps = BARS_PER_SESSION - start_index
    lo_cache = {}
    for _ in range(int(replays)):
        px = entry
        kind = "neither"
        trade_r = None
        for step in range(n_steps):
            bar_index = start_index + step
            if bar_index not in lo_cache:
                lo_b = max(1, bar_index - window)
                hi_b = min(BARS_PER_SESSION - 1, bar_index + window)
                cands = []
                for ratios in ratio_pool:
                    for k in range(lo_b, hi_b + 1):
                        cands.append(ratios[k - 1])
                lo_cache[bar_index] = cands
            _o, h, low, c = lo_cache[bar_index][rng.randrange(len(lo_cache[bar_index]))]
            hi, lo, cl = px * h, px * low, px * c
            if trade_r is None:
                if long and lo <= stop:
                    kind, trade_r = "stop", -1.0
                elif long and hi >= target:
                    kind, trade_r = "target", r_multiple
                elif not long and hi >= stop:
                    kind, trade_r = "stop", -1.0
                elif not long and lo <= target:
                    kind, trade_r = "target", r_multiple
            px = cl
        if trade_r is None:
            risk = abs(entry - stop)
            trade_r = 0.0 if risk == 0 else ((px - entry) / risk if long else (entry - px) / risk)
        counts[kind] += 1
        closes.append(px)
        rs.append(trade_r)
        if kind == "target" or px > entry:
            greens += 1
    n = float(replays)
    ordered = sorted(closes)

    def _q(p: float) -> float:
        i = min(len(ordered) - 1, max(0, int(round(p * (len(ordered) - 1)))))
        return ordered[i]

    mc = {
        "replays": int(replays),
        "bars": n_steps,
        "target_first": counts["target"] / n,
        "stop_first": counts["stop"] / n,
        "neither": counts["neither"] / n,
        "green": greens / n,
        "avg_r": sum(rs) / n,
        "close_p05": _q(0.05),
        "close_p50": _q(0.50),
        "close_p95": _q(0.95),
    }
    return {
        "ok": True,
        "degraded": False,
        "reason": None,
        "symbol": symbol,
        "seed": seed,
        "r": r_multiple,
        "breakeven": 1.0 / (1.0 + r_multiple),
        "entry_bar": entry_bar,
        "mc": mc,
        "history": {
            "sessions": len(pool),
            "fired": len(pool),
            "target": hist_counts["target"],
            "stop": hist_counts["stop"],
            "neither": hist_counts["neither"],
            "avg_r": sum(hist_r) / len(hist_r),
            "rule": "same clock and same fractional stop and target on every full session in the pool",
        },
        "verdict_lines": _verdict(mc["target_first"], mc["stop_first"], mc["neither"], mc["avg_r"], r_multiple),
        "source": "in-memory bars only; no Yahoo; no Stooq; no Alpaca IEX disk cache",
        "not_a_prediction": True,
    }


def main(argv: list[str] | None = None) -> int:
    """Print JSON from a sessions document on stdin. Does not read or write a bar cache."""
    parser = argparse.ArgumentParser(description="Print a Time Machine JSON verdict from stdin sessions.")
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--entry", type=float, required=True)
    parser.add_argument("--stop", type=float, required=True)
    parser.add_argument("--target", type=float, required=True)
    parser.add_argument("--entry-time", required=True)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--replays", type=int, default=10000)
    args = parser.parse_args(argv)
    sessions = json.loads(sys.stdin.read())
    doc = run(args.symbol, args.entry, args.stop, args.target, args.entry_time, sessions,
              seed=args.seed, replays=args.replays)
    json.dump(doc, sys.stdout, indent=1)
    sys.stdout.write("\n")
    return 0 if doc.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
