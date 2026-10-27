"""Historical operational-experience simulation (not weight training).

Weekly as-of clock, point-in-time data gate, deterministic decisions, an external
orchestrator that scores outcomes only after they are published, and an append-only
experience ledger. Importing this package puts the repo root on sys.path so
`agent.*` imports work when the CLI is launched as a script.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

__version__ = "hist-sim-2026-10-27.1"
