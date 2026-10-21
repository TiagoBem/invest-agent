#!/usr/bin/env python3
"""Host-session queue tool for the daily pipeline (provider grok-bot-host-session).

The pipeline writes one request per role into <base>/daily/queue/requests/<request_id>.json and exits 10.
Whoever answers (an interactive session or the unattended routine turn) uses ONLY the queued packet:

  list     --as-of D                 pending request ids for date D (role, attempt, layer order)
  show     REQUEST_ID                compact view: prompt, rules, previous errors, tool outputs, evidence, prior claims
  template REQUEST_ID                JSON skeleton of a valid output for that role
  validate REQUEST_ID FILE           validate an output JSON against the queued packet (writes nothing)
  answer   REQUEST_ID FILE --by WHO  validate, then write the response with provenance (refuses invalid output)
  abstain  REQUEST_ID --reason R --detail TEXT --by WHO   write a validated abstention

Exit codes: 0 ok, 1 invalid output / nothing written, 2 usage error. Never fabricate values: every number must be a
value_ref to a tool output present in the packet; the validator enforces this."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.agents import specs as SP  # noqa: E402
from agent.agents.validate import validate_output  # noqa: E402
from agent.common.timeutil import iso_lisbon, now_utc  # noqa: E402

ABSTAIN_REASONS = ["provider_unavailable", "provider_timeout", "insufficient_evidence", "required_evidence_missing",
                   "licence_excluded_evidence", "out_of_scope", "invalid_output_after_retry"]


def qdir(base) -> Path:
    return Path(base) / "daily" / "queue"


def load_req(base, rid) -> dict:
    p = qdir(base) / "requests" / f"{rid}.json"
    if not p.exists():
        sys.exit(f"no such request: {p}")
    return json.loads(p.read_text())


def pending(base, as_of) -> list[dict]:
    q = qdir(base)
    mp = Path(base) / "daily" / as_of / "manifest.json"
    ids = None
    if mp.exists():
        m = json.loads(mp.read_text())
        for st in m.get("stages", []):
            if st.get("stage") == "agents":
                ids = list(st.get("pending") or [])   # latest invocation's pending set ([] when complete)
    out = []
    for p in sorted((q / "requests").glob("*.json")) if (q / "requests").exists() else []:
        r = json.loads(p.read_text())
        if r["packet"].get("as_of") != as_of or (q / "responses" / p.name).exists():
            continue
        if ids is not None and r["request_id"] not in ids:
            continue                                   # stale request from an earlier invocation: not needed now
        out.append({"request_id": r["request_id"], "role": r["role"], "attempt": r["attempt"],
                    "previous_errors": len(r.get("previous_errors") or []), "written_at_lisbon": r.get("written_at_lisbon")})
    order = {r: i for i, r in enumerate(SP.ORDER)} if hasattr(SP, "ORDER") else {}
    return sorted(out, key=lambda x: (order.get(x["role"], 99), x["role"]))


def _short(v, n=160):
    s = v if isinstance(v, str) else json.dumps(v, sort_keys=True, default=str)
    return s if len(s) <= n else s[:n] + "…"


def show(base, rid):
    r = load_req(base, rid)
    pk = r["packet"]
    print(f"request {rid}  role={r['role']}  attempt={r['attempt']}  as_of={pk.get('as_of')}  cutoff={pk.get('information_cutoff')}")
    print("\n== PROMPT ==\n" + r["prompt"])
    print("\n== QUESTION ==\n" + pk.get("question", ""))
    if r.get("previous_errors"):
        print("\n== PREVIOUS VALIDATION ERRORS (fix these) ==")
        for e in r["previous_errors"]:
            print(" -", e)
    print(f"\n== MISSING REQUIRED EVIDENCE == {pk.get('missing_required_evidence')}")
    print(f"\n== TOOL OUTPUTS ({len(pk.get('tool_outputs', []))}) : id | label | value unit | null_reason ==")
    for o in pk.get("tool_outputs", []):
        print(f" {o['output_id']} | {o.get('label')} | {o.get('value')} {o.get('unit') or ''} | {o.get('null_reason') or ''}")
    print(f"\n== EVIDENCE ({len(pk.get('evidence', []))}) ==")
    for e in pk.get("evidence", []):
        print(f" {e.get('evidence_id') or e.get('id')}: {_short(e.get('content'))}")
    if pk.get("excluded"):
        print(f"\n== EXCLUDED BY LICENCE GATE ({len(pk['excluded'])}) == " +
              ", ".join(sorted({x['source_id'] + ':' + x['reason'] for x in pk['excluded']})))
    for k in ("forecast_gate", "forecast_proposal"):
        if pk.get(k) is not None:
            print(f"\n== {k.upper()} ==\n" + json.dumps(pk[k], indent=1, sort_keys=True, default=str))
    if pk.get("prior_outputs"):
        print("\n== PRIOR ROLE OUTPUTS ==")
        for po in pk["prior_outputs"]:
            print(f" [{po.get('role')}] status={po.get('status')} {po.get('abstention_reason') or ''}")
            for c in po.get("claims", []):
                print(f"   {c['claim_id']} ({c['claim_type']},{c['confidence']}): {c['statement']} refs={c.get('value_refs')}")
    print("\n== OUTPUT RULES == JSON with keys allowed by output_schema; required: status, claims (or abstention_reason "
          "when status=abstain). Each claim: claim_id, claim_type, statement (no digits except dates/identifiers; "
          "put rule names like `R/1` in backticks), value_refs (tool output ids from this packet), source_refs "
          "(evidence ids), derived_from (claim ids), confidence; 'unknown' claims need unknown_reason.")
    print("output_schema keys:", sorted(r["output_schema"].get("properties", {})))


def template(base, rid):
    r = load_req(base, rid)
    print(json.dumps({"status": "ok", "claims": [{"claim_id": "XXX-1", "claim_type": "observed_fact", "statement": "…",
                     "value_refs": [], "source_refs": [], "derived_from": [], "confidence": "medium"}]}, indent=2))


def _validate(r, out):
    out = dict(out, role=r["role"], spec_version=r["spec_version"])
    _, errs = validate_output(json.loads(json.dumps(out)), SP.load(r["role"]), r["packet"])
    return out, errs


def write(base, rid, out, by) -> int:
    r = load_req(base, rid)
    out, errs = _validate(r, out)
    if errs:
        print(f"{rid} {r['role']} INVALID — nothing written:")
        for e in errs:
            print(" -", e)
        return 1
    dest = qdir(base) / "responses" / f"{rid}.json"
    if dest.exists():
        print(f"{rid} already answered ({dest}); not overwritten")
        return 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"output": out, "provenance": {
        "provider": "grok-bot-host-session", "model": "unreported", "produced_by": by,
        "answered_from": "queued evidence packet only", "produced_at_lisbon": iso_lisbon(now_utc()),
        "request_id": rid}}, indent=2, sort_keys=True))
    print(f"{rid} {r['role']} written by '{by}'")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-dir", default=str(ROOT))
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("list"); a.add_argument("--as-of", required=True); a.add_argument("--json", action="store_true")
    for c in ("show", "template"):
        sp.add_parser(c).add_argument("request_id")
    a = sp.add_parser("validate"); a.add_argument("request_id"); a.add_argument("file")
    a = sp.add_parser("answer"); a.add_argument("request_id"); a.add_argument("file"); a.add_argument("--by", required=True)
    a = sp.add_parser("abstain"); a.add_argument("request_id"); a.add_argument("--reason", choices=ABSTAIN_REASONS, required=True)
    a.add_argument("--detail", required=True); a.add_argument("--by", required=True)
    ns = ap.parse_args(argv)
    b = ns.base_dir
    if ns.cmd == "list":
        p = pending(b, ns.as_of)
        if ns.json:
            print(json.dumps(p, indent=2))
        else:
            print(f"{len(p)} pending for {ns.as_of}")
            for x in p:
                print(f" {x['request_id']}  {x['role']}  attempt={x['attempt']}  previous_errors={x['previous_errors']}")
        return 0
    if ns.cmd == "show":
        show(b, ns.request_id); return 0
    if ns.cmd == "template":
        template(b, ns.request_id); return 0
    if ns.cmd == "validate":
        r = load_req(b, ns.request_id)
        _, errs = _validate(r, json.loads(Path(ns.file).read_text()))
        print("VALID" if not errs else "INVALID:\n - " + "\n - ".join(errs))
        return 0 if not errs else 1
    if ns.cmd == "answer":
        return write(b, ns.request_id, json.loads(Path(ns.file).read_text()), ns.by)
    if ns.cmd == "abstain":
        return write(b, ns.request_id, {"status": "abstain", "claims": [], "abstention_reason": ns.reason,
                                        "abstention_detail": ns.detail}, ns.by)


if __name__ == "__main__":
    sys.exit(main())
