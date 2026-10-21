"""BLS series (studies/ pinned vintages, public domain) aligned to monthly panels, with the labelled availability
ASSUMPTION of agent.adapters.bls.assumed_available (reference month k usable from the first day of month k+2, UTC).
CPI-U NSA is not revised (PIT-clean); unemployment rate / payrolls are latest-vintage (revision bias, flagged)."""
from ..adapters import bls
from ..snapshots import SnapshotStore
from ..studies import STUDIES_BASE

WINDOWS = [(1987, 1996), (1997, 2006), (2007, 2016), (2017, 2026)]


def load(base=STUDIES_BASE) -> dict:
    st = SnapshotStore(base)
    L = []
    for a, b in WINDOWS:
        e = st.latest_ok(f"bls:v1:{a}-{b}")
        L.append(bls.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]))
    out = {}
    for o in bls.merge(L):
        out.setdefault(o.series_id.split(":", 1)[1], {})[o.observation_time[:7]] = o.value
    return out


def attach(panel: dict, series: dict, names=("CUUR0000SA0", "LNS14000000", "CES0000000001")) -> dict:
    ms = panel["months"]
    panel["macro"] = {n: [series.get(n, {}).get(m) for m in ms] for n in names}
    panel["avail_macro"] = {n: [bls.assumed_available(n, m) for m in ms] for n in names}
    return panel
