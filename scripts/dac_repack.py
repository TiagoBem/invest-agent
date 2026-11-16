"""Re-freeze the DAC day packet after a scheduled event (ECB/FOMC decision) without re-running the agents.

    .venv/bin/python scripts/dac_repack.py --as-of 2026-10-29            # dry run: writes scratch/repack/<date>/
    .venv/bin/python scripts/dac_repack.py --as-of 2026-10-29 --write    # keeps the old packet as 00_pacote.prev_*.json

Steps: refresh the Fed and ECB press RSS stores and the BLS/BEA/Eurostat release calendars; re-collect free evidence at cutoff = now; keep the earlier cutoff as
information_cutoff_r<N> in inputs.json; rebuild the bundle and the packet. Box env only. Prints the packet sha256,
the cutoff and the gaps. If the RSS has no decision item yet, the ecb gap stays (no decision is ever written by hand)."""
from __future__ import annotations

import argparse, hashlib, json, os, shutil, sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--no-rss", action="store_true")
    ap.add_argument("--no-mq", action="store_true", help="skip the D-148 live model questions")
    ap.add_argument("--no-mq-refresh", action="store_true", help="use the PIT cache on disk (no Treasury/ECB/NY Fed fetch)")
    a = ap.parse_args(argv)
    os.environ.setdefault("INVEST_AGENT_DAILY_BOX_ENV", "1")
    from agent.cli import maybe_load_box_env
    maybe_load_box_env()
    from agent.collectors.__main__ import main as collectors_main
    from agent.common.fetch import fetch
    from agent.common.hashchain import canonical_json, sha256_hex
    from agent.daily import bundle as B
    from agent.daily.free_evidence import collect_live
    from agent.debate.day_packet import build_day_packet
    base = REPO
    rss = {}
    if not a.no_rss:
        # D-139: the release calendars (BLS, BEA, Eurostat) are refreshed in the same pass; each is one polite request.
        for name in ("fed_press_rss", "ecb_press_rss", "bls_release_calendar", "bea_release_calendar",
                     "eurostat_release_calendar"):
            try:
                rss[name] = collectors_main(["run", name])
            except SystemExit as e:
                rss[name] = e.code
            except Exception as e:
                rss[name] = f"error {type(e).__name__}"
    run = base / "daily" / a.as_of
    inputs = json.loads((run / "inputs.json").read_text())
    cutoff = datetime.now(timezone.utc).isoformat(timespec="seconds")
    n = sum(1 for k in inputs if k.startswith("information_cutoff_r"))
    inputs[f"information_cutoff_r{n}"] = inputs["information_cutoff"]
    inputs["information_cutoff"] = cutoff
    inputs["free_evidence"] = collect_live(base, a.as_of, fetch, cutoff, universe=inputs.get("universe"))
    inputs["free_evidence_refreshed_at_lisbon"] = cutoff
    mq = None
    if not a.no_mq:
        # D-148: live model-only questions (Fed cut/hike 20d, 5d vol, 5d direction at climatology). With --write they
        # are registered in debate/model_questions/ledger.jsonl before the debate and matured ones are settled.
        from agent.evaluation import model_questions as MQ
        mq = {"refresh": None if a.no_mq_refresh else MQ.refresh_cache()}
        if a.write:
            mq.update(MQ.run_day(base, a.as_of))
        else:
            mq["block"] = MQ.live_block(a.as_of)
        inputs["free_evidence"] = {**(inputs["free_evidence"] or {}), "model_questions": mq["block"]}
    bundle, _ = B.build(base, inputs)
    bsha = sha256_hex(canonical_json(bundle))
    packet = build_day_packet(inputs, bundle, bsha)
    body = json.dumps(packet, indent=2, sort_keys=True, default=str)
    psha = hashlib.sha256(body.encode()).hexdigest()
    if a.write:
        dest = base / "debate" / a.as_of / "00_pacote.json"
        if dest.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            shutil.copy2(dest, dest.with_name(f"00_pacote.prev_{stamp}.json"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(body)
        (run / "inputs.json").write_text(json.dumps(inputs, indent=2, sort_keys=True, default=str))
        (run / "bundle.json").write_text(json.dumps(bundle, indent=2, sort_keys=True))
    else:
        dest = base / "scratch" / "repack" / a.as_of / "00_pacote.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(body)
    print(json.dumps({"packet": str(dest.relative_to(base)), "sha256": psha, "bundle_sha256": bsha, "cutoff": cutoff,
                      "rss": rss, "ecb_latest_policy_press": (packet.get("ecb_policy") or {}).get("latest_policy_press"),
                      "gaps": packet.get("gaps"),
                      "model_questions": None if mq is None else {
                          "status": mq["block"].get("status"), "gaps": mq["block"].get("gaps"),
                          "register": mq.get("register"), "settle": mq.get("settle"), "portfolio": mq.get("portfolio"),
                          "p_use": {q: v["p_use"] for q, v in (mq["block"].get("questions") or {}).items()}}},
                     indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
