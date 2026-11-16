#!/usr/bin/env python3
"""CLI for the pending morning report (D-155/D-161). Logic lives in agent.daily.report_pending."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.daily.report_pending import write_if_missing  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-dir", default=str(ROOT))
    ap.add_argument("--as-of", required=True)
    a = ap.parse_args(argv)
    info = write_if_missing(Path(a.base_dir), a.as_of)
    print(f"report_pending={info['pending']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
