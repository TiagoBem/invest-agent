"""Packet drops manifest and per-thesis source coverage (D-124 enforcement, D-138).

The DAC packet (`debate/<date>/00_pacote.json`, built by `agent/debate/day_packet.py` / `scripts/dac_repack.py`) carries
one block per source family. D-124 requires every source in the packet to feed the analysis: each thesis cites it,
or ADV attacks with it, or JUI records why it was skipped. This module does two read-only things:

* `derive_drops(packet)`  -> a drops manifest when the packet has none: one entry per family, `ok` when the block is
  present, `explicit_gap` when a gap line names it, `missing` otherwise (the fan-in treats `missing` as DEGRADED).
* `coverage(packet, theses)` -> for each thesis, the families it cites (by evidence-id prefix) and the families that
  were available (`ok`) but not cited. Uncited families are coverage warnings: ADV should attack with them and JUI
  should note them. They never make a day DEGRADED by themselves.
"""
from __future__ import annotations

# family -> (packet keys that carry it, gap-line prefixes, evidence-id prefixes)
FAMILIES: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "rates_ust": (("rates",), ("rates:",), ("T:rates:ust", "T:rates:obs:", "T:rates:fed_h15:")),
    "fx_ecb": (("fx",), ("fx:",), ("T:fx:",)),
    "prices_iex": (("prices", "price_series", "vehicle_stats"), ("prices:", "vehicles:"), ("T:price:",)),
    "news": (("news",), ("news:",), ("E:news:", "T:news:")),
    "fed_policy": (("fed_policy", "fed", "fed_policy_path"), ("fed:", "fed_policy:", "fed_path:"),
                   ("E:fed:", "T:fed:", "T:rates:fed_h15:")),
    # D-155: the ECB block carries Polymarket ECB odds keys and press titles but no E:ecb: id; citing an ECB odds key
    # is ECB-policy coverage (9 Nov: JUI had to explain a warning the packet could not satisfy).
    "ecb_policy": (("ecb_policy",), ("ecb:", "ecb_policy:"), ("E:ecb:", "T:ecb:", "T:odds:polymarket:ecb:")),
    "nyfed": (("nyfed_rates",), ("nyfed:",), ("T:rates:nyfed:", "T:fed:implied:nyfed")),
    "polymarket": (("policy_odds_market",), ("polymarket:",), ("T:odds:polymarket:",)),
    "cftc_tff": (("cot_tff",), ("cftc_tff:", "cot:"), ("T:positioning:cftc_tff:",)),
    "x_narrative": (("x_narrative",), ("x_narrative:",), ("T:narrative:x:",)),
    "bls": (("bls_prints",), ("bls:",), ("T:macro:bls:",)),
    "sec_ex99": (("sec_ex99", "sec_ex99_outputs"), ("sec:", "ex99:", "earnings:"),
                 ("T:sec:", "E:sec:")),
    "holdings": (("holdings",), ("holdings:", "portfolio:"), ("E:portfolio:", "T:portfolio:")),
}


def _present(value) -> bool:
    if value is None:
        return False
    if isinstance(value, (list, dict, str)):
        return len(value) > 0
    return True


def _ex99_rows(packet: dict) -> bool:
    base = packet.get("ex99_baseline") if isinstance(packet.get("ex99_baseline"), dict) else {}
    return bool(packet.get("sec_ex99") or packet.get("sec_ex99_outputs") or base.get("next_window_outputs")
                or base.get("rows") or base.get("outputs"))


def derive_drops(packet: dict) -> list[dict]:
    gaps = [str(g) for g in packet.get("gaps") or []]
    drops = []
    for fam, (keys, gap_prefixes, _) in FAMILIES.items():
        hits = [g for g in gaps if g.startswith(gap_prefixes)]
        if fam == "sec_ex99" and "ex99_baseline" in packet and not _ex99_rows(packet):
            # D-155: a baseline header with 0 EX-99 rows is not citable evidence; it is an explicit gap, not "ok"
            status = "explicit_gap"
            hits = hits or ["ex99: 0 EX-99 rows and an empty earnings window"]
        elif any(_present(packet.get(k)) for k in keys):
            status = "ok"
        elif hits:
            status = "explicit_gap"
        elif not any(k in packet for k in keys):
            continue                     # family not part of this packet schema (older packet)
        else:
            status = "missing"
        drops.append({"id": fam, "status": status, "keys": list(keys), "gaps": hits, "derived": True})
    return drops


def cited_families(evidence_ids) -> set[str]:
    out = set()
    for eid in evidence_ids or []:
        for fam, (_, _, prefixes) in FAMILIES.items():
            if str(eid).startswith(prefixes):
                out.add(fam)
    return out


def coverage(packet: dict, theses: dict[str, dict]) -> dict:
    drops = packet.get("drops") if isinstance(packet.get("drops"), list) and packet.get("drops") else derive_drops(packet)
    available = sorted(d["id"] for d in drops if isinstance(d, dict) and d.get("status") == "ok" and d.get("id") in FAMILIES)
    per = {}
    union: set[str] = set()
    for role, thesis in theses.items():
        if not isinstance(thesis, dict):
            continue
        cited = cited_families(thesis.get("evidence_ids"))
        union |= cited
        per[role] = {"cited": sorted(cited), "uncited_available": sorted(set(available) - cited)}
    team_uncited = sorted(set(available) - union)
    warnings = [f"{fam}: available in the packet but cited by no thesis (ADV attacks with it or JUI records why)"
                for fam in team_uncited]
    return {"available": available, "per_thesis": per, "team_uncited": team_uncited, "warnings": warnings}
