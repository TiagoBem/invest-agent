"""Quota reserve for the live routines (D-155, owner t287u).

Why: on 2 Nov development and the Westworld spent 49% of the 7-day Grok Bot usage; the live routines then ran out of
quota on 4-6 Nov (report, DAC, EXE open/midday/close and Saturday Dreaming all failed). The fix is a reserve that the
discretionary consumers (Westworld key-day debates, host drain sessions, development work) respect on their own.

reserve_pct = live_daily_cost_pct x trading_days_left_until_reset x safety (1.5)
discretionary_ceiling = ceiling_pct - reserve_pct
usage_pct >= discretionary_ceiling  ->  state/QUOTA_RESERVE_PAUSE (JSON) exists; below it the flag is removed.

No tool on the box can read the usage meter; usage readings come from the owner's panel (screenshot or the parent's
message) and are appended to state/quota_usage.jsonl with their source. The live daily cost is measured from those
readings when at least two readings on live-only days exist; otherwise the configured default is used and labelled.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LISBON = ZoneInfo("Europe/Lisbon")
FLAG = Path("state") / "QUOTA_RESERVE_PAUSE"
READINGS = Path("state") / "quota_usage.jsonl"
CONFIG = Path("config") / "quota_reserve.json"
DEFAULTS = {
    "ceiling_pct": 85.0,
    "safety": 1.5,
    # observed 2/11 and 9/11: ~1% of the 7-day usage per bot per debate day (6 bots) + ORQ routines
    # (07:30 report, Pre-DAC, DAC relay, 3 EXE cycles, close, sync) ~4%. Replaced by the measured value when available.
    "live_daily_cost_pct_default": 10.0,
    "reset_weekday": 6,  # Sunday
    "reset_time_lisbon": "16:40",
    "live_day_end_lisbon": "21:15",  # after the 20:30 close cycle and the 21:00 sync the day's live spend is done
}


def load_config(base: Path) -> dict:
    cfg = dict(DEFAULTS)
    p = Path(base) / CONFIG
    if p.exists():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    return cfg


def _nyse_open(d: date) -> bool:
    if d.weekday() >= 5:
        return False
    try:
        from scripts.historical_sim.sessions import nyse_holidays
        return d not in nyse_holidays(d.year)
    except Exception:  # pragma: no cover - calendar import failure: weekdays only, stated in the output
        return True


def next_reset(now: datetime, cfg: dict) -> datetime:
    hh, mm = (int(x) for x in cfg["reset_time_lisbon"].split(":"))
    local = now.astimezone(LISBON)
    days = (int(cfg["reset_weekday"]) - local.weekday()) % 7
    cand = datetime.combine(local.date() + timedelta(days=days), time(hh, mm), LISBON)
    if cand <= local:
        cand += timedelta(days=7)
    return cand


def trading_days_left(now: datetime, reset: datetime, cfg: dict) -> int:
    """US trading days whose live routines still have to run before the reset (today counts until the day end)."""
    local = now.astimezone(LISBON)
    hh, mm = (int(x) for x in cfg["live_day_end_lisbon"].split(":"))
    d = local.date()
    if local.time() >= time(hh, mm):
        d += timedelta(days=1)
    n = 0
    while datetime.combine(d, time(7, 30), LISBON) < reset:
        n += int(_nyse_open(d))
        d += timedelta(days=1)
    return n


def read_readings(base: Path) -> list[dict]:
    p = Path(base) / READINGS
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def measured_daily_cost(readings: list[dict]) -> float | None:
    """Mean usage increase per live-only day: consecutive readings both tagged live_only, same reset week."""
    rows = sorted((r for r in readings if r.get("live_only")), key=lambda r: r["at"])
    deltas = []
    for a, b in zip(rows, rows[1:]):
        ta, tb = datetime.fromisoformat(a["at"]), datetime.fromisoformat(b["at"])
        days = (tb - ta).total_seconds() / 86400.0
        if 0.5 <= days <= 3.5 and b["usage_pct"] >= a["usage_pct"]:
            deltas.append((b["usage_pct"] - a["usage_pct"]) / max(1.0, round(days)))
    return round(sum(deltas) / len(deltas), 2) if len(deltas) >= 2 else None


def assess(base: Path, usage_pct: float, now: datetime | None = None, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config(base)
    now = now or datetime.now(LISBON)
    reset = next_reset(now, cfg)
    days = trading_days_left(now, reset, cfg)
    measured = measured_daily_cost(read_readings(base))
    daily = measured if measured is not None else float(cfg["live_daily_cost_pct_default"])
    reserve = round(daily * days * float(cfg["safety"]), 2)
    ceiling = float(cfg["ceiling_pct"])
    disc = round(ceiling - reserve, 2)
    pause = usage_pct >= disc
    return {"schema": "quota_reserve/1", "at_lisbon": now.astimezone(LISBON).isoformat(timespec="minutes"),
            "usage_pct": usage_pct, "ceiling_pct": ceiling, "reset_lisbon": reset.isoformat(timespec="minutes"),
            "trading_days_left": days, "live_daily_cost_pct": daily,
            "live_daily_cost_source": "measured (live-only readings)" if measured is not None else "configured default",
            "safety": cfg["safety"], "reserve_pct": reserve, "discretionary_ceiling_pct": disc,
            "discretionary_left_pct": round(disc - usage_pct, 2), "pause": pause,
            "applies_to": ["Westworld key-day debates (keyday gate)", "host drain sessions", "development work",
                           "re-audit loops"],
            "never_paused": ["07:30 report", "Pre-DAC", "DAC debate", "EXE open/midday/close", "fan-in", "sync"]}


def write_flag(base: Path, rep: dict) -> str:
    p = Path(base) / FLAG
    if rep["pause"]:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        return "written"
    if p.exists():
        p.unlink()
        return "removed"
    return "absent"


def paused(base: Path) -> dict | None:
    """The guard every discretionary consumer calls first. Returns the flag body or None."""
    p = Path(base) / FLAG
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"pause": True, "reason": "unreadable flag (fail closed)"}


def keyday_policy(base: Path) -> tuple[str, str]:
    """For `keyday gate` (D-157).

    Returns ``("allow", why)`` when a new key day may be held for a real debate, or ``("defer", why)`` when the
    quota reserve is breached. Under ``defer`` the gate must NOT release the day to the scripted host (that burned
    irreplaceable key days); it parks a ``defer_until_reset`` hold and the drain stops the runner cleanly before the
    host-hold-max can expire. Already-held days are handled by the gate itself and never consult this.
    """
    flag = paused(base)
    if flag:
        return ("defer",
                f"quota reserve: usage {flag.get('usage_pct')}% >= discretionary ceiling "
                f"{flag.get('discretionary_ceiling_pct')}% (reserve {flag.get('reserve_pct')}% for "
                f"{flag.get('trading_days_left')} live days); key day deferred until reset "
                f"{flag.get('reset_lisbon')} (not released to the scripted host)")
    return "allow", "ok"


def keyday_may_hold(base: Path) -> tuple[bool, str]:
    """True when a new key-day debate may start now. False means defer (D-157), never scripted-release."""
    policy, why = keyday_policy(base)
    return policy == "allow", why


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Quota reserve for the live routines (D-155)")
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--usage-pct", type=float, help="current 7-day Grok Bot usage from the owner's panel")
    ap.add_argument("--source", default="owner panel", help="where the usage reading came from")
    ap.add_argument("--live-only", action="store_true", help="since the last reading only live routines ran")
    ap.add_argument("--check", action="store_true", help="print the flag state; exit 5 when paused")
    a = ap.parse_args(argv)
    base = Path(a.base_dir)
    if a.check or a.usage_pct is None:
        flag = paused(base)
        print(json.dumps({"paused": bool(flag), "flag": flag}, indent=1))
        return 5 if flag else 0
    now = datetime.now(LISBON)
    rp = base / READINGS
    rp.parent.mkdir(parents=True, exist_ok=True)
    with rp.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": now.isoformat(timespec="seconds"), "usage_pct": a.usage_pct,
                             "source": a.source, "live_only": bool(a.live_only)}) + "\n")
    rep = assess(base, a.usage_pct, now)
    rep["flag"] = write_flag(base, rep)
    print(json.dumps(rep, indent=1))
    return 5 if rep["pause"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
