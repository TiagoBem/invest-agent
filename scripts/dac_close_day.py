#!/usr/bin/env python3
"""Close a DAC day through the fan-in guard. Exit 2 when the day is DEGRADED."""
from __future__ import annotations

import sys
from pathlib import Path

# runnable as `python3 scripts/dac_close_day.py` without PYTHONPATH=. (D-153); behaviour unchanged
_REPO = str(Path(__file__).resolve().parents[1])
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

from agent.debate.fan_in import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
