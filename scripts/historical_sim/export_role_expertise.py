"""Distil the lived hist-sim (advanced_lived/) into per-role expertise for the real DAC bots.

python3 -m scripts.historical_sim.export_role_expertise [--root lived|rule|<path>] [--last-n 8]

Reads (read-only, safe mid-run: a partial trailing JSONL line is skipped):
  <root>/lessons.jsonl   day + monthly consolidated records
  <root>/decisions.jsonl daily target weights + NAV
  <root>/state.json      running stats/weights (may be mid-write; retried, optional)
  <root>/progress_advanced.json
Writes <root>/expertise/<ROLE>.md and <ROLE>.json for QNT, MAC, ADV, JUI, RSK, EXE.

Never writes outside <root>/expertise/. Never touches the rule baseline unless --root rule is given
(and then only <advanced>/expertise/).
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from .clock import STUDIES
except ImportError:  # run as a plain script
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.historical_sim.clock import STUDIES  # type: ignore

ROLES = ("QNT", "MAC", "ADV", "JUI", "RSK", "EXE")
SERIES = ("eurusd", "ust10y", "us_mkt")
LISBON = ZoneInfo("Europe/Lisbon")
SCHEMA = "dac_role_expertise/1"
CONF_BUCKETS = ((0.0, 0.01), (0.01, 0.03), (0.03, 0.06), (0.06, 0.10), (0.10, 1.0))

PIT_RULES = [
    "PIT-1: Raciocina só com o que estava publicado até ao `as_of` do pacote. Never use knowledge of what happened after the as-of (crises, policy moves, prices, regime names coined later).",
    "PIT-2: Se te lembras do desfecho real (memória paramétrica), isso é leakage, não skill: ignora-o e marca `parametric_leakage_risk`.",
    "PIT-3: Uma série só é pontuada quando o próximo print é publicado (reveal_at); nunca antecipes a revelação.",
    "PIT-4: Cada número citado tem de vir de um tool output / evidence id do pacote do dia.",
    "PIT-5: Sem dados (GDELT, single-stock bars antes do IEX) = `unknown`/abstain, não inventar.",
]


# ---------------------------------------------------------------- io
def read_jsonl(p: Path) -> list[dict]:
    out: list[dict] = []
    if not p.exists():
        return out
    with p.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # partial trailing line while the runner writes
    return out


def read_json(p: Path, tries: int = 5) -> dict:
    for _ in range(tries):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (json.JSONDecodeError, OSError):
            time.sleep(0.2)
    return {}


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(Path(__file__).resolve().parents[2]))
    except ValueError:
        return str(p)


# ---------------------------------------------------------------- scoring helpers
def brier(p: float, up: bool) -> float:
    return (p - (1.0 if up else 0.0)) ** 2


def call_hit(p: float, up: bool) -> int | None:
    if abs(p - 0.5) < 1e-9:
        return None  # no directional call
    return int((p > 0.5) == up)


class Acc:
    """Accumulator for one forecaster stream."""

    def __init__(self) -> None:
        self.n = 0
        self.calls = 0
        self.hits = 0
        self.bsum = 0.0
        self.base_bsum = 0.0
        self.by_conf: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        self.by_year: dict[str, list[float]] = defaultdict(lambda: [0, 0.0, 0.0])  # n, brier, base brier

    def add(self, p: float, up: bool, base_p: float | None, day: str) -> None:
        self.n += 1
        b = brier(p, up)
        self.bsum += b
        bb = brier(base_p, up) if base_p is not None else None
        if bb is not None:
            self.base_bsum += bb
        h = call_hit(p, up)
        if h is not None:
            self.calls += 1
            self.hits += h
            c = abs(p - 0.5)
            for lo, hi in CONF_BUCKETS:
                if lo <= c < hi:
                    k = f"{lo:.2f}-{hi:.2f}"
                    self.by_conf[k][0] += 1
                    self.by_conf[k][1] += h
                    break
        y = self.by_year[day[:4]]
        y[0] += 1
        y[1] += b
        y[2] += bb if bb is not None else 0.0

    def to_dict(self) -> dict:
        d = {
            "n": self.n,
            "calls": self.calls,
            "hits": self.hits,
            "hit_rate": round(self.hits / self.calls, 4) if self.calls else None,
            "brier": round(self.bsum / self.n, 5) if self.n else None,
            "base_brier": round(self.base_bsum / self.n, 5) if self.n else None,
        }
        if self.n:
            d["brier_skill_vs_base"] = round((self.base_bsum - self.bsum) / self.n, 5)
        d["hit_by_confidence"] = {
            k: {"calls": v[0], "hits": v[1], "hit_rate": round(v[1] / v[0], 4) if v[0] else None}
            for k, v in sorted(self.by_conf.items())
        }
        d["by_year"] = {
            k: {"n": int(v[0]), "brier": round(v[1] / v[0], 5), "base_brier": round(v[2] / v[0], 5)}
            for k, v in sorted(self.by_year.items())
        }
        return d


def why_pattern(s: str) -> str:
    s = re.sub(r"[+-]?\d+(\.\d+)?%?", "#", s or "")
    return re.sub(r"\s+", " ", s).strip()[:80]


# ---------------------------------------------------------------- export
def build(root: Path, last_n: int = 8) -> dict[str, dict]:
    lessons = read_jsonl(root / "lessons.jsonl")
    decisions = read_jsonl(root / "decisions.jsonl")
    state = read_json(root / "state.json")
    progress = read_json(root / "progress_advanced.json")

    days = [r for r in lessons if r.get("record_type") == "day"]
    cons = [r for r in lessons if r.get("record_type") == "consolidated"]
    by_day = {r["day"]: r for r in days}

    # outcomes keyed by (made_day, series)
    outcomes: dict[tuple[str, str], dict] = {}
    for r in days:
        for s in r.get("settled") or []:
            if s.get("status") == "scored" and s.get("made_day") and s.get("series"):
                outcomes[(s["made_day"], s["series"])] = s

    brains = Counter(r.get("brain") for r in days)
    first_day = days[0]["day"] if days else None
    last_day = days[-1]["day"] if days else None
    meta = {
        "schema": SCHEMA,
        "root": _rel(root),
        "generated_at_lisbon": datetime.now(LISBON).strftime("%Y-%m-%d %H:%M %Z"),
        "days_covered": len(days),
        "days_total": progress.get("days_total"),
        "first_day": first_day,
        "last_day": last_day,
        "brain_days": dict(brains),
        "scored_outcomes": len(outcomes),
        "leakage_flag_days": sum(1 for r in days if r.get("parametric_leakage_risk")),
        "nav_paper": progress.get("nav_paper", state.get("nav")),
        "drawdown": progress.get("drawdown"),
        "gaps": progress.get("gaps", []),
        "caveat": "Paper hist-sim with host-lived debate; parametric_leakage_risk on host days; not evidence of live edge.",
        # D-141: which packet generation each lived day saw, and the lived fan-in tally (v1 days have none).
        "packet_versions": dict(Counter(str(r.get("packet_version", 1)) for r in days)),
        "fan_in": dict(Counter((r.get("fan_in") or {}).get("status", "pre_D141") for r in days)),
    }

    # ---- forecaster streams
    acc: dict[str, dict[str, Acc]] = defaultdict(lambda: defaultdict(Acc))
    adv_delta: dict[str, list[float]] = defaultdict(list)  # Brier(p_after_adv) - Brier(p) per series (rule QNT/MAC)
    adv_host = defaultdict(Acc)
    adv_whys: Counter = Counter()
    host_base_defer = Counter()
    rsk_whys: Counter = Counter()
    why_hits: dict[str, dict[str, list[int]]] = {"QNT": defaultdict(lambda: [0, 0]), "MAC": defaultdict(lambda: [0, 0])}
    role_events: dict[str, list[dict]] = {r: [] for r in ROLES}

    for r in days:
        d = r["day"]
        for s, t in (r.get("roles") or {}).items():
            o = outcomes.get((d, s))
            if not o:
                continue
            up = bool(o.get("up"))
            base_p = (t.get("BASE") or {}).get("p")
            for role in ("QNT", "MAC"):
                rule = t.get(role) or {}
                host = t.get(f"host_{role}") or {}
                if "p" in rule:
                    acc[role][f"{s}:rule"].add(rule["p"], up, base_p, d)
                    if "p_after_adv" in rule:
                        adv_delta[s].append(brier(rule["p_after_adv"], up) - brier(rule["p"], up))
                if "p" in host:
                    acc[role][f"{s}:host"].add(host["p"], up, base_p, d)
                    h = call_hit(host["p"], up)
                    if h is not None:
                        k = why_pattern(rule.get("why", ""))
                        why_hits[role][k][0] += 1
                        why_hits[role][k][1] += h
            if "host_ADV" in t:
                a = t["host_ADV"]
                adv_host[s].add(a["p"], up, base_p, d)
                ok = brier(a["p"], up) < brier(r.get("m0_before", {}).get(s, base_p or 0.5), up)
                adv_whys[(why_pattern(a.get("why", "")), ok)] += 1
                role_events["ADV"].append({"day": d, "series": s, "p": a["p"], "up": up, "won": ok, "why": a.get("why", "")})
            if "host_BASE" in t:
                host_base_defer[s] += 1
            if "host_RSK" in t:
                rsk_whys[why_pattern(t["host_RSK"].get("why", ""))] += 1
                role_events["RSK"].append({"day": d, "series": s, "why": t["host_RSK"].get("why", ""), "up": up})

    # ---- JUI: M0 after vs before (settled records carry both Brier)
    jui = {s: {"n": 0, "helped": 0, "hurt": 0, "tie": 0, "brier_pre": 0.0, "brier_post": 0.0, "jui_weighting_broke": 0} for s in SERIES}
    broken_by_role: dict[str, Counter] = {"QNT": Counter(), "MAC": Counter(), "JUI": Counter()}
    for r in days:
        for st in r.get("settled") or []:
            if st.get("status") != "scored":
                continue
            s = st.get("series")
            if s not in jui:
                continue
            j = jui[s]
            j["n"] += 1
            bpre, bpost = st.get("brier_pre", 0.0), st.get("brier_post", 0.0)
            j["brier_pre"] += bpre
            j["brier_post"] += bpost
            j["helped" if bpost < bpre - 1e-12 else "hurt" if bpost > bpre + 1e-12 else "tie"] += 1
            note = st.get("broken_inference_note", "")
            m = re.match(r"inference broke at (QNT|MAC|JUI-weighting)", note)
            ev = {"day": st.get("made_day"), "settled_on": r["day"], "series": s, "note": note,
                  "brier_pre": round(bpre, 4), "brier_post": round(bpost, 4), "pnl_frac": st.get("pnl_frac")}
            if m:
                who = "JUI" if m.group(1) == "JUI-weighting" else m.group(1)
                if who == "JUI":
                    j["jui_weighting_broke"] += 1
                why = re.search(r"\((.*)\)\s*$", note)
                broken_by_role[who][(s, why_pattern(why.group(1)) if why else "")] += 1
                role_events[who].append({**ev, "kind": "broke"})
            elif note.startswith("debate beat base"):
                role_events["JUI"].append({**ev, "kind": "won"})
                made = by_day.get(st.get("made_day") or "", {})
                t = (made.get("roles") or {}).get(s, {})
                for role in ("QNT", "MAC"):
                    hp = (t.get(f"host_{role}") or t.get(role) or {}).get("p")
                    if hp is not None and call_hit(hp, bool(st.get("up"))) == 1:
                        role_events[role].append({**ev, "kind": "won", "p": hp,
                                                  "why": (t.get(f"host_{role}") or t.get(role) or {}).get("why", "")})
    for j in jui.values():
        n = j["n"] or 1
        j["brier_pre"] = round(j["brier_pre"] / n, 5)
        j["brier_post"] = round(j["brier_post"] / n, 5)
        j["skill_post_vs_pre"] = round(j["brier_pre"] - j["brier_post"], 5)

    # ---- RSK / EXE from decisions
    nav_path = [(d["day"], d.get("nav")) for d in decisions if d.get("nav") is not None]
    peak, mdd = 0.0, 0.0
    for _, v in nav_path:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1.0 if peak else 0.0)
    w_abs = Counter()
    sign_hit = {s: [0, 0] for s in SERIES}
    pnl_by_series = defaultdict(float)
    pnl_by_bucket: dict[str, list[float]] = defaultdict(lambda: [0, 0.0])
    for r in days:
        for st in r.get("settled") or []:
            if st.get("status") != "scored":
                continue
            s = st["series"]
            pnl = st.get("pnl_frac") or 0.0
            pnl_by_series[s] += pnl
            w = ((by_day.get(st.get("made_day") or "", {}).get("rsk_weight")) or {}).get(s)
            if w is None:
                continue
            aw = abs(w)
            b = "0" if aw == 0 else "<=0.2%" if aw <= 0.002 else "<=0.5%" if aw <= 0.005 else "<=1%" if aw <= 0.01 else ">1%"
            pnl_by_bucket[b][0] += 1
            pnl_by_bucket[b][1] += pnl
            if w != 0:
                sign_hit[s][0] += 1
                sign_hit[s][1] += int((w > 0) == bool(st.get("up")))
    turnover, trade_days, prev = 0.0, 0, {}
    flat_days, max_gross = 0, 0.0
    for d in decisions:
        tw = {s: (v or {}).get("weight", 0.0) for s, v in (d.get("targets") or {}).items()}
        cur = {**prev, **tw}
        dt = sum(abs(cur.get(s, 0.0) - prev.get(s, 0.0)) for s in set(cur) | set(prev))
        turnover += dt
        trade_days += int(dt > 1e-12)
        gross = sum(abs(v) for v in cur.values())
        max_gross = max(max_gross, gross)
        flat_days += int(gross < 1e-12)
        for v in tw.values():
            w_abs["0" if v == 0 else "<=0.2%" if abs(v) <= 0.002 else "<=0.5%" if abs(v) <= 0.005 else "<=1%" if abs(v) <= 0.01 else ">1%"] += 1
        prev = cur

    # ---- assemble per-role json
    def top(counter: Counter, n: int = 6) -> list[dict]:
        return [{"series": k[0], "pattern": k[1], "count": v} for k, v in counter.most_common(n)]

    def why_table(role: str) -> list[dict]:
        rows = [{"pattern": k, "calls": v[0], "hit_rate": round(v[1] / v[0], 4)} for k, v in why_hits[role].items() if v[0] >= 5]
        return sorted(rows, key=lambda x: -x["calls"])[:8]

    out: dict[str, dict] = {}
    for role in ("QNT", "MAC"):
        streams = {k: v.to_dict() for k, v in sorted(acc[role].items())}
        st_stats = {k: v for k, v in (state.get("stats") or {}).items() if k.endswith(":" + role)}
        out[role] = {
            **meta, "role": role,
            "streams": streams,
            "runner_stats": {k: {"n": v.get("n"), "hits": v.get("hits"),
                                 "hit_rate": round(v["hits"] / v["n"], 4) if v.get("n") else None,
                                 "last50_hit": round(sum(v.get("recent", [])) / len(v["recent"]), 3) if v.get("recent") else None}
                             for k, v in st_stats.items()},
            "runner_weights": {k: round(v, 4) for k, v in (state.get("weights") or {}).items() if k.endswith(":" + role)},
            "broke_count": sum(broken_by_role[role].values()),
            "won_count": sum(1 for e in role_events[role] if e.get("kind") == "won"),
            "top_broken_inference": top(broken_by_role[role]),
            "signal_patterns_host_hit": why_table(role),
        }
        out[role]["n"] = sum(v["n"] for k, v in streams.items() if k.endswith(":host"))
        out[role]["hits"] = sum(v["hits"] for k, v in streams.items() if k.endswith(":host"))
        calls = sum(v["calls"] for k, v in streams.items() if k.endswith(":host"))
        out[role]["hit_rate"] = round(out[role]["hits"] / calls, 4) if calls else None
    adv_series = {}
    for s in SERIES:
        dl = adv_delta.get(s, [])
        adv_series[s] = {"rule_shading_n": len(dl),
                         "rule_shading_mean_brier_delta": round(sum(dl) / len(dl), 6) if dl else None,
                         "rule_shading_helped": sum(1 for x in dl if x < 0),
                         "rule_shading_hurt": sum(1 for x in dl if x > 0),
                         "host_adv": adv_host[s].to_dict() if s in adv_host else None}
    adv_won = sum(1 for e in role_events["ADV"] if e["won"])
    out["ADV"] = {**meta, "role": "ADV", "by_series": adv_series,
                  "n": len(role_events["ADV"]), "hits": adv_won,
                  "hit_rate": round(adv_won / len(role_events["ADV"]), 4) if role_events["ADV"] else None,
                  "helped": adv_won, "hurt": len(role_events["ADV"]) - adv_won,
                  "top_attack_patterns": [{"pattern": k[0], "won": k[1], "count": v} for k, v in adv_whys.most_common(8)]}
    tot = {k: sum(j[k] for j in jui.values()) for k in ("n", "helped", "hurt", "tie", "jui_weighting_broke")}
    out["JUI"] = {**meta, "role": "JUI", "by_series": jui, **tot,
                  "hits": tot["helped"], "hit_rate": round(tot["helped"] / tot["n"], 4) if tot["n"] else None,
                  "brier_post_mean": progress.get("brier_post_mean"), "brier_pre_mean": progress.get("brier_pre_mean"),
                  "host_deferred_to_base": dict(host_base_defer),
                  "top_broken_inference": top(broken_by_role["JUI"]),
                  "monthly_calibration_tail": [{"month": c.get("month"), "calibration": c.get("calibration")} for c in cons[-6:]]}
    sh_n = sum(v[0] for v in sign_hit.values()); sh_h = sum(v[1] for v in sign_hit.values())
    out["RSK"] = {**meta, "role": "RSK", "n": sh_n, "hits": sh_h, "hit_rate": round(sh_h / sh_n, 4) if sh_n else None,
                  "sign_hit_by_series": {s: {"n": v[0], "hits": v[1], "hit_rate": round(v[1] / v[0], 4) if v[0] else None} for s, v in sign_hit.items()},
                  "weight_distribution": dict(w_abs),
                  "pnl_by_abs_weight_bucket": {k: {"n": v[0], "pnl_frac_sum": round(v[1], 6)} for k, v in sorted(pnl_by_bucket.items())},
                  "max_drawdown_from_decisions": round(mdd, 5), "max_gross": round(max_gross, 5),
                  "host_rsk_patterns": [{"pattern": k, "count": v} for k, v in rsk_whys.most_common(6)],
                  "series_pnl_positive": sum(1 for v in pnl_by_series.values() if v > 0),
                  "series_pnl_negative": sum(1 for v in pnl_by_series.values() if v < 0)}
    out["EXE"] = {**meta, "role": "EXE", "n": len(decisions), "hits": None, "hit_rate": None,
                  "turnover_sum_abs_dweight": round(turnover, 5), "trade_days": trade_days, "flat_days": flat_days,
                  "avg_turnover_per_trade_day": round(turnover / trade_days, 6) if trade_days else None,
                  "pnl_frac_by_series": {k: round(v, 6) for k, v in pnl_by_series.items()},
                  "nav_first": nav_path[0][1] if nav_path else None, "nav_last": nav_path[-1][1] if nav_path else None,
                  "max_drawdown_from_decisions": round(mdd, 5), "max_gross": round(max_gross, 5),
                  "fallback_rule_days": brains.get("rule_dac_v1", 0)}

    for role in ROLES:
        ev = role_events[role]
        out[role]["recent_broke"] = [e for e in ev if e.get("kind") == "broke"][-last_n:]
        out[role]["recent_won"] = [e for e in ev if e.get("kind") == "won"][-last_n:]
        if role in ("ADV", "RSK"):
            out[role]["recent_events"] = ev[-last_n:]
    out["_meta"] = meta
    out["_consolidated_tail"] = [c.get("lesson") for c in cons[-3:]]
    return out


# ---------------------------------------------------------------- markdown
def pct(x) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


def fmt_stream_table(streams: dict) -> list[str]:
    rows = ["| stream | n | calls | hit | Brier | base Brier | skill vs base |", "|---|---|---|---|---|---|---|"]
    for k, v in streams.items():
        rows.append(f"| {k} | {v['n']} | {v['calls']} | {pct(v['hit_rate'])} | {v['brier']} | {v['base_brier']} | {v.get('brier_skill_vs_base')} |")
    return rows


ROLE_TITLE = {
    "QNT": "QNT — quant analyst (momentum / base rates)",
    "MAC": "MAC — macro analyst (rates, CPI, FX transmission)",
    "ADV": "ADV — adversary / challenger",
    "JUI": "JUI — judge / forecast auditor (M0 before → after)",
    "RSK": "RSK — risk officer (sizing ≤3%)",
    "EXE": "EXE — execution (weights, turnover, PnL)",
}


def doctrine(role: str, j: dict) -> list[str]:
    """Rules derived from the stats (data-driven, not hand-picked outcomes)."""
    L: list[str] = []
    if role in ("QNT", "MAC"):
        for k, v in j["streams"].items():
            if not k.endswith(":host") or v["n"] < 15:
                continue
            s = k.split(":")[0]
            sk = v.get("brier_skill_vs_base")
            if v["n"] < 50:
                L.append(f"- **{s}**: amostra pequena (n={v['n']}, hit {pct(v['hit_rate'])}, skill {sk:+.4f}) — no conclusion yet; treat as BASE + tiny tilt.")
                continue
            if sk is not None and sk <= 0:
                L.append(f"- **{s}**: o teu p não bate o base rate (skill {sk:+.4f}, n={v['n']}). Default = shrink towards BASE; only deviate >2pp with a fresh, packet-cited reason.")
            elif sk is not None:
                L.append(f"- **{s}**: edge positivo vs base (skill {sk:+.4f}, n={v['n']}, hit {pct(v['hit_rate'])}). Keep the signal, keep size small until n≥500.")
            hc = v.get("hit_by_confidence", {})
            hi = [(b, x) for b, x in hc.items() if x["calls"] >= 10]
            if hi:
                best = max(hi, key=lambda t: t[1]["hit_rate"] or 0)
                worst = min(hi, key=lambda t: t[1]["hit_rate"] or 1)
                L.append(f"  - {s}: confidence band |p−0.5| {best[0]} hits {pct(best[1]['hit_rate'])} (n={best[1]['calls']}); band {worst[0]} hits {pct(worst[1]['hit_rate'])} (n={worst[1]['calls']}). Calibra: só alarga a convicção na banda que paga.")
        for b in j.get("top_broken_inference", [])[:3]:
            L.append(f"- Failure mode ({b['series']}, {b['count']}×): `{b['pattern']}` → this signal shape broke your inference; demand confirmation from a 2nd channel before leaning on it.")
        for p in j.get("signal_patterns_host_hit", [])[:4]:
            tag = "works" if (p["hit_rate"] or 0) >= 0.53 else "coin-flip" if (p["hit_rate"] or 0) >= 0.47 else "anti-signal"
            L.append(f"- Signal `{p['pattern']}`: hit {pct(p['hit_rate'])} over {p['calls']} host calls → {tag}.")
    elif role == "ADV":
        for s, v in j["by_series"].items():
            d = v["rule_shading_mean_brier_delta"]
            if d is None:
                continue
            verdict = "ajudou (reduziu Brier)" if d < 0 else "piorou (aumentou Brier)" if d > 0 else "neutro"
            L.append(f"- {s}: shading QNT/MAC p→p_after_adv {verdict}: mean ΔBrier {d:+.6f} (helped {v['rule_shading_helped']} / hurt {v['rule_shading_hurt']}).")
        L.append(f"- Host ADV overrides: won {j['helped']} / lost {j['hurt']} (vs M0_before). Attack the *evidence base* (n, z, regime), not the direction alone.")
        L.append("- Quando um analista tem hit≈50% com n>300 (z>−2…+2), o teu ataque correcto é 'no demonstrated edge → shrink to base', não inverter o sinal.")
    elif role == "JUI":
        for s, v in j["by_series"].items():
            if v["n"]:
                L.append(f"- {s}: post vs pre helped {v['helped']} / hurt {v['hurt']} / tie {v['tie']} (n={v['n']}); Brier pre {v['brier_pre']} → post {v['brier_post']} (skill {v['skill_post_vs_pre']:+.5f}); JUI-weighting broke {v['jui_weighting_broke']}×.")
        for s, v in j["by_series"].items():
            if v["n"] >= 50 and abs(v["brier_post"] - 0.25) < 0.003:
                L.append(f"- {s}: post Brier {v['brier_post']} ≈ 0.25 = nível cara-ou-coroa. O ganho vs pre vem de encolher um base mal calibrado para 0.5, não de skill direccional (helped {pct(v['helped'] / v['n'])}).")
        L.append("- Se o skill post-vs-pre for ≤0 numa série, a tua ponderação está a destruir valor: move M0_after no máximo ±2pp do base e exige ≥2 roles concordantes.")
        L.append(f"- Host deferred to BASE {sum(j['host_deferred_to_base'].values())}× when base Brier beat debate — keep doing it; humility is a skill.")
    elif role == "RSK":
        for s, v in j["sign_hit_by_series"].items():
            if v["n"]:
                L.append(f"- {s}: sign of weight right {pct(v['hit_rate'])} (n={v['n']}).")
        for b, v in j["pnl_by_abs_weight_bucket"].items():
            L.append(f"- |w| {b}: n={v['n']}, Σpnl_frac {v['pnl_frac_sum']:+.6f}.")
        L.append(f"- Max drawdown {pct(j['max_drawdown_from_decisions'])}; max gross {pct(j['max_gross'])}. Hard cap 3% per name stays; with no demonstrated edge (hit≈50%) size ≤0.5%, flat at p∈[0.49,0.51].")
        L.append("- Size by *demonstrated* edge (n≥30 and Brier < base), never by conviction text.")
    elif role == "EXE":
        L.append(f"- Turnover Σ|Δw| {j['turnover_sum_abs_dweight']} over {j['trade_days']} trade days (avg {j['avg_turnover_per_trade_day']}); flat days {j['flat_days']}.")
        L.append(f"- PnL by series (frac of NAV): {j['pnl_frac_by_series']}. NAV {j['nav_first']} → {j['nav_last']}.")
        L.append("- The sim charges no fees/slippage, so this PnL is gross; in live, daily ±0.1–0.2pp flips would be pure cost — batch changes <0.25pp, prefer no-trade bands.")
        L.append(f"- {j['fallback_rule_days']} days fell back to rule_dac_v1 (host timeout): execute only on a decided packet; on timeout hold, don't improvise.")
    return L


def render_md(role: str, j: dict) -> str:
    L = [f"# {ROLE_TITLE[role]} — expertise from lived hist-sim",
         "",
         f"_Generated {j['generated_at_lisbon']} · days_covered {j['days_covered']}/{j.get('days_total')} "
         f"({j['first_day']} → {j['last_day']}) · brain {j['brain_days']} · scored outcomes {j['scored_outcomes']}_",
         "",
         f"> {j['caveat']} Gaps: {', '.join(j.get('gaps') or []) or 'none'}.",
         "",
         "## Hard PIT rules (não negociáveis)", *[f"- {r}" for r in PIT_RULES], "",
         "## Headline stats",
         f"- n={j.get('n')} · hits={j.get('hits')} · hit_rate={pct(j.get('hit_rate'))}" +
         (f" · helped={j.get('helped')} · hurt={j.get('hurt')}" if 'helped' in j else ""),
         ""]
    if role in ("QNT", "MAC"):
        L += ["## Brier / hit by series (rule = runner formula, host = lived role)", *fmt_stream_table(j["streams"]), ""]
        if j.get("runner_stats"):
            L += ["Runner running stats (state.json): " + ", ".join(f"{k} {v['hits']}/{v['n']} ({pct(v['hit_rate'])}, last50 {v['last50_hit']})" for k, v in j["runner_stats"].items()), ""]
    L += ["## What works / failure modes (derived from the ledger)", *doctrine(role, j), ""]
    if role == "ADV" and j.get("top_attack_patterns"):
        L += ["## Attack patterns (host ADV)", *[f"- `{p['pattern']}` won={p['won']} ×{p['count']}" for p in j["top_attack_patterns"]], ""]
    if role == "JUI" and j.get("monthly_calibration_tail"):
        L += ["## Monthly calibration tail", *[f"- {m['month']}: " + ", ".join(f"{s} pre {c.get('brier_pre', 0):.4f}→post {c.get('brier_post', 0):.4f} (n={c.get('n')})" for s, c in (m['calibration'] or {}).items()) for m in j["monthly_calibration_tail"]], ""]
    if role == "RSK" and j.get("host_rsk_patterns"):
        L += ["## Host RSK sizing notes", *[f"- `{p['pattern']}` ×{p['count']}" for p in j["host_rsk_patterns"]], ""]
    if j.get("recent_broke"):
        L += ["## Last lessons where this role's inference broke", *[f"- {e['day']} {e['series']}: {e['note']} (Brier pre {e['brier_pre']} → post {e['brier_post']})" for e in j["recent_broke"]], ""]
    if j.get("recent_won"):
        L += ["## Last wins", *[f"- {e['day']} {e['series']}: {e.get('note','')} {('— ' + e['why']) if e.get('why') else ''}" for e in j["recent_won"]], ""]
    if j.get("recent_events"):
        L += ["## Recent role events", *[f"- {e['day']} {e['series']}: {e.get('why','')}" + (f" (won={e['won']})" if 'won' in e else "") for e in j["recent_events"]], ""]
    L += ["## How to use this", "- Lê isto antes do pacote DAC das 09:30; cita a estatística, não a memória.",
          "- Re-sync: regenerado aos 500 / 1000 / fim dos dias (export_role_expertise → inject_role_expertise).", ""]
    return "\n".join(L)


def resolve_root(arg: str) -> Path:
    if arg == "lived":
        return STUDIES / "advanced_lived"
    if arg == "rule":
        return STUDIES / "advanced"
    return Path(arg)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="lived")
    ap.add_argument("--last-n", type=int, default=8)
    a = ap.parse_args(argv)
    root = resolve_root(a.root)
    data = build(root, a.last_n)
    outdir = root / "expertise"
    outdir.mkdir(parents=True, exist_ok=True)
    for role in ROLES:
        j = data[role]
        (outdir / f"{role}.json").write_text(json.dumps(j, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        (outdir / f"{role}.md").write_text(render_md(role, j), encoding="utf-8")
    (outdir / "_meta.json").write_text(json.dumps({**data["_meta"], "consolidated_tail": data["_consolidated_tail"]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    m = data["_meta"]
    print(f"expertise written: {outdir} days_covered={m['days_covered']} last_day={m['last_day']}")
    for role in ROLES:
        j = data[role]
        print(f"  {role}: n={j.get('n')} hits={j.get('hits')} hit_rate={j.get('hit_rate')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
