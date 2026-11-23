"""Lean context for the DAC bots (D-176): short fixed core + on-demand sections, fixed node contracts.

Why: the live day packet `00_pacote.json` is ~0.85 MB of JSON (~1.3 MB indented), and every bot reads it whole in
round 0 although most sections only matter when a thesis touches them. Context that is pushed instead of pulled
costs tokens on every round and dilutes attention. Here the packet is split, losslessly, into:

  00_core.json            small keys inline (< INLINE_MAX chars), digests of the model questions, and an index of
                          every on-demand section (path, bytes, sha256, one-line description, when to read it).
  ondemand/<key>.json     each large section verbatim (byte-identical JSON value; sha256 in the index).

Nothing is dropped: `verify_split` rebuilds the full packet from core + sections and compares sha256. The core
doctrine (docs/doctrine/CORE_DOCTRINE.md) points to the full doctrine for detail. Bots read a section only when a
thesis needs it; evidence ids keep pointing at the same keys.

CLI:
  python -m agent.debate.lean_context split --packet debate/<day>/00_pacote.json --out <dir>   (writes core + sections)
  python -m agent.debate.lean_context measure --packet debate/<day>/00_pacote.json            (sizes only, no writes)
The split is written to a separate directory; lived days are never modified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

SCHEMA = "dac_core_packet/1"
INLINE_MAX = 4000
CHARS_PER_TOKEN = 4  # rough planning ratio for JSON; reported as an estimate only
WHEN = {
    "price_series": "a thesis needs multi-day price history (trend, vol, levels) for its symbol",
    "fed": "a thesis cites a Fed speech/statement or FOMC text",
    "cot_tff": "a thesis uses CFTC positioning",
    "positioning": "a thesis uses positioning context",
    "policy_odds_market": "a thesis uses Polymarket policy odds (context, not a channel)",
    "policy_odds": "a thesis uses model policy odds",
    "nyfed_rates": "a thesis uses EFFR/repo/bill rates",
    "model_questions": "you own a model question (12_mq_<ROLE>.json) or need channel evaluation detail",
    "rates": "a thesis uses Treasury yields",
    "evidence_keys": "you need the exact evidence id to cite",
    "fed_policy_path": "a thesis uses the forward policy path",
    "x_narrative": "a thesis uses X narrative counts (context, not a channel)",
    "fx": "a thesis uses FX levels",
    "calendar": "a thesis depends on a scheduled release or event time",
    "fed_policy": "a thesis uses the latest FOMC decision / EFFR level",
    "news": "a thesis cites a headline",
    "prices": "a thesis needs the latest close of a vehicle",
    "ecb_policy": "a thesis uses ECB policy or odds",
    "bls_prints": "a thesis uses a BLS print",
}


def _dump(v) -> str:
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _shape(v) -> str:
    if isinstance(v, dict):
        return f"object with {len(v)} keys: {', '.join(list(v)[:8])}"
    if isinstance(v, list):
        return f"list of {len(v)} items"
    return type(v).__name__


def mq_digest(mq: dict) -> dict:
    """One line per model question: p_use, climatology, verdict, promoted flag (numbers copied, not recomputed)."""
    out = {}
    for q, d in ((mq or {}).get("questions") or {}).items():
        if not isinstance(d, dict):
            continue
        out[q] = {k: d.get(k) for k in ("p_use", "p_model", "climatology", "verdict", "bss_so_far", "n_scored",
                                        "evidence_id", "family", "promoted") if k in d}
    ch = ((mq or {}).get("channels") or {}).get("questions") or {}
    promoted = sorted(f"{q}:{c}" for q, by in ch.items() if isinstance(by, dict)
                      for c, v in by.items() if isinstance(v, dict) and v.get("promoted"))
    return {"questions": out, "promoted_channels": promoted, "rule": (mq or {}).get("rule")}


def split(packet: dict, inline_max: int = INLINE_MAX) -> tuple[dict, dict]:
    """-> (core, sections). sections: {key: value} for every key moved out of the core."""
    core = {"schema": SCHEMA, "source_schema": packet.get("schema"), "inline": {}, "ondemand": [],
            "read_rule": "Round 0: read this core and docs/doctrine/CORE_DOCTRINE.md. Open an on-demand section only "
                         "when a thesis needs it (see `when`). Cite evidence ids exactly as in the section."}
    sections = {}
    for k, v in packet.items():
        s = _dump(v)
        if len(s) <= inline_max:
            core["inline"][k] = v
            continue
        sections[k] = v
        core["ondemand"].append({"key": k, "path": f"ondemand/{k}.json", "chars": len(s), "sha256": _sha(s),
                                 "shape": _shape(v), "when": WHEN.get(k, "a thesis needs this section")})
    if "model_questions" in packet:
        core["model_questions_digest"] = mq_digest(packet["model_questions"])
    core["ondemand"].sort(key=lambda e: -e["chars"])
    core["packet_sha256"] = _sha(_dump(packet))
    return core, sections


def rebuild(core: dict, sections: dict) -> dict:
    full = dict(core["inline"])
    full.update(sections)
    return full


def verify_split(packet: dict, core: dict, sections: dict) -> bool:
    return _sha(_dump(rebuild(core, sections))) == core["packet_sha256"] == _sha(_dump(packet))


def measure(packet: dict, inline_max: int = INLINE_MAX) -> dict:
    core, sections = split(packet, inline_max)
    full = len(_dump(packet))
    c = len(_dump(core))
    return {"full_chars": full, "core_chars": c, "reduction_pct": round(100 * (1 - c / full), 1),
            "full_tokens_est": full // CHARS_PER_TOKEN, "core_tokens_est": c // CHARS_PER_TOKEN,
            "ondemand_sections": len(sections), "lossless": verify_split(packet, core, sections)}


def write_split(packet_path: Path, out: Path, inline_max: int = INLINE_MAX) -> dict:
    packet = json.loads(Path(packet_path).read_text(encoding="utf-8"))
    core, sections = split(packet, inline_max)
    if not verify_split(packet, core, sections):
        raise RuntimeError("lean split is not lossless; nothing written")
    out = Path(out)
    (out / "ondemand").mkdir(parents=True, exist_ok=True)
    core["source_packet"] = str(packet_path)
    (out / "00_core.json").write_text(json.dumps(core, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in sections.items():
        (out / "ondemand" / f"{k}.json").write_text(_dump(v), encoding="utf-8")
    return measure(packet, inline_max) | {"out": str(out)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lean_context")
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("split", "measure"):
        p = sp.add_parser(name)
        p.add_argument("--packet", required=True)
        p.add_argument("--inline-max", type=int, default=INLINE_MAX)
        if name == "split":
            p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "measure":
        print(json.dumps(measure(json.loads(Path(a.packet).read_text()), a.inline_max), indent=1))
    else:
        print(json.dumps(write_split(Path(a.packet), Path(a.out), a.inline_max), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
