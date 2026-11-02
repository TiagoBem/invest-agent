"""Write INJECT_<ROLE>.md for every role. Does not deliver the brief and does not start the runner."""
from __future__ import annotations

from .expertise import main

if __name__ == "__main__":
    raise SystemExit(main())
