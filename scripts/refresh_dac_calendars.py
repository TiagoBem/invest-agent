"""Fill the vintage store the DAC day packet reads. Opt-in. Not called by the morning routine.

    python scripts/refresh_dac_calendars.py --print
    python scripts/refresh_dac_calendars.py --cik 320193
    python scripts/refresh_dac_calendars.py --store "$INVEST_AGENT_COLLECT_DIR"

Runs BLS iCal, Fed press RSS, ECB press RSS, Eurostat iCal, and (when --cik is given) SEC 8-K item 2.02
into the collections directory `day_packet.store_dirs` reads. Does not fetch a third-party earnings calendar.
BEA has no adapter. SEC 8-K needs SEC_CONTACT_EMAIL in the environment or the 0600 box env file.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.debate.day_packet import calendar_refresh_commands


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="scripts/refresh_dac_calendars.py")
    ap.add_argument("--cik", nargs="*", type=int, default=[])
    ap.add_argument("--store", default=None)
    ap.add_argument("--print", action="store_true", help="print the collector commands and do not fetch")
    a = ap.parse_args(argv)
    cmds = calendar_refresh_commands(a.cik or None, a.store)
    if a.print:
        for cmd in cmds:
            print(" ".join(cmd))
        return 0
    from agent.collectors.__main__ import main as collectors_main
    rc = 0
    for cmd in cmds:
        # cmd is ["python", "-m", "agent.collectors", "run", ...]; collectors main takes argv from "run"
        code = collectors_main(cmd[3:])
        if code:
            rc = code
    return rc


if __name__ == "__main__":
    sys.exit(main())
