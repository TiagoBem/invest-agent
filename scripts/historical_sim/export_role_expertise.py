"""Write per-role dossiers. See expertise.write_injects. Read-only on the sim run."""
from __future__ import annotations

from .expertise import main

if __name__ == "__main__":
    raise SystemExit(main())
