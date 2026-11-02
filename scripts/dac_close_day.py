#!/usr/bin/env python3
"""Close a DAC day through the fan-in guard. Exit 2 when the day is DEGRADED."""
from __future__ import annotations

import sys
from pathlib import Path

from agent.debate.fan_in import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
