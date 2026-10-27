"""Historical operational-experience simulation (not weight training).

Weekly as-of clock (1979, `ledger.jsonl`) and a separate daily advanced clock
(2000 NYSE sessions, `ledger_advanced.jsonl`, `lessons.jsonl`). Point-in-time
gate, deterministic M0, external score only after publication. Importing this
package puts the repo root on sys.path so `agent.*` imports work from the CLI.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

__version__ = "hist-sim-2026-10-27.1"
