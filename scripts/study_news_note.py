#!/usr/bin/env python3
"""Standalone GDELT news-metadata note (NOT the daily routine). Metadata, not read content.

  fetch  [--day D]                 pin GDELT ArtList snapshots into studies/data/snapshots (RateGate + one 429 retry)
  step   --day D                   build bundle, run news_verifier -> geopolitical_analyst via host-session queue
                                   (studies/news/D/queue); prints pending request ids or writes the note when complete
  answer --day D REQUEST_ID FILE --by WHO   validate a host answer against the queued packet and write it"""
import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.agents.providers import HostSessionProvider  # noqa: E402
from agent.studies import STUDIES_BASE, news_note as N  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    s = sub.add_parser("step")
    s.add_argument("--day", required=True)
    a = sub.add_parser("answer")
    a.add_argument("--day", required=True)
    a.add_argument("request_id")
    a.add_argument("file")
    a.add_argument("--by", required=True)
    x = p.parse_args(argv)
    if x.cmd == "fetch":
        for e in N.fetch():
            print(e["source_key"], e["status"], e["http_status"])
        return 0
    root = STUDIES_BASE / "news" / x.day
    if x.cmd == "answer":
        errs = N.answer(root / "queue", x.request_id, Path(x.file).read_text(), x.by)
        print("\n".join(errs) or "written")
        return 1 if errs else 0
    root.mkdir(parents=True, exist_ok=True)
    bf = root / "bundle.json"
    if not bf.exists():                       # the bundle is pinned at the first step: later steps reuse it
        bf.write_text(json.dumps(N.build_bundle(N.latest_entries(x.day)), indent=1, sort_keys=True))
    b = json.loads(bf.read_text())
    r = N.run(b, root, HostSessionProvider(root / "queue"))
    if r["status"] != "complete":
        print("pending:", " ".join(r["pending_request_ids"]))
        return 10
    (root / "note.md").write_text(N.render(r, b))
    shutil.copy(root / "note.md", ROOT / "reports" / f"news_metadata_note_{x.day}.md")
    print(root / "note.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
