"""In-memory point-in-time corpus. A value is visible only when publication_time <= as-of."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from agent.core.pit import LeakageError


@dataclass(frozen=True)
class Point:
    pub: datetime
    obs: str
    value: float
    series: str


@dataclass(frozen=True)
class GdeltBucket:
    """One (release day, event day) aggregate. `pub` is DATEADDED + 1 calendar day, never SQLDATE."""
    pub: datetime
    added: str          # YYYY-MM-DD of DATEADDED
    sql: str            # YYYY-MM-DD event day
    n: int
    mentions: int
    tone_sum: float
    conflict: int
    coop: int
    material: int


@dataclass
class Corpus:
    mkt: list[Point] = field(default_factory=list)
    cpi: list[Point] = field(default_factory=list)
    ust: list[Point] = field(default_factory=list)
    fx: list[Point] = field(default_factory=list)
    gdelt: list[GdeltBucket] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # D-141: extra point-in-time channels from agg/pit_ext.json (curve, FX crosses, EFFR/target, CFTC TFF).
    # name -> points sorted by pub; an absent name is an absent channel, never a filled one.
    ext: dict = field(default_factory=dict)

    def __post_init__(self):
        self.mkt.sort(key=lambda p: p.pub)
        self.cpi.sort(key=lambda p: p.pub)
        self.ust.sort(key=lambda p: p.pub)
        self.fx.sort(key=lambda p: p.pub)
        self.gdelt.sort(key=lambda g: (g.pub, g.sql))
        self._mkt_pubs = [p.pub for p in self.mkt]
        self._cpi_pubs = [p.pub for p in self.cpi]
        self._ust_pubs = [p.pub for p in self.ust]
        self._fx_pubs = [p.pub for p in self.fx]
        self._gdelt_pubs = [g.pub for g in self.gdelt]
        self.ext = {k: sorted(v, key=lambda p: p.pub) for k, v in (self.ext or {}).items()}
        self._ext_pubs = {k: [p.pub for p in v] for k, v in self.ext.items()}

    def visible_ext(self, name: str, as_of: datetime) -> list[Point]:
        """Points of an extra channel published at or before as_of. Unknown name -> empty list."""
        if name not in self.ext:
            return []
        out = self.ext[name][:_cut(self._ext_pubs[name], as_of)]
        # Sorted by pub, so the last visible point bounds every earlier one (O(1) gate, not O(n)).
        if out and out[-1].pub > as_of:
            raise LeakageError(f"{name} published {out[-1].pub.isoformat()} after {as_of.isoformat()}")
        return out


def _cut(pubs: list[datetime], as_of: datetime) -> int:
    if as_of.tzinfo is None:
        raise LeakageError("as-of must be timezone-aware")
    return bisect_right(pubs, as_of)


def visible_points(points: list[Point], pubs: list[datetime], as_of: datetime) -> list[Point]:
    out = points[:_cut(pubs, as_of)]
    for p in out:
        if p.pub > as_of:
            raise LeakageError(f"{p.series} published {p.pub.isoformat()} after {as_of.isoformat()}")
    return out


def visible_gdelt(corpus: Corpus, as_of: datetime) -> list[GdeltBucket]:
    out = corpus.gdelt[:_cut(corpus._gdelt_pubs, as_of)]
    for g in out:
        if g.pub > as_of:
            raise LeakageError(f"GDELT bucket published {g.pub.isoformat()} after {as_of.isoformat()}")
        if g.pub.date() <= _parse_day(g.sql):
            # Publication must be strictly after the event calendar day (at least +1 day,
            # and DATEADDED itself is not the event date). A same-day pub is a bug.
            raise LeakageError(f"GDELT pub {g.pub.date().isoformat()} is not after event day {g.sql}")
    return out


def _parse_day(s: str):
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


def pub_from_dateadded(added_yyyymmdd: str) -> datetime:
    """Release lag: visible from 00:00 UTC on the calendar day after DATEADDED. Not the event date."""
    if len(added_yyyymmdd) != 8 or not added_yyyymmdd.isdigit():
        raise ValueError(f"DATEADDED not YYYYMMDD: {added_yyyymmdd!r}")
    y, m, d = int(added_yyyymmdd[:4]), int(added_yyyymmdd[4:6]), int(added_yyyymmdd[6:8])
    nxt = datetime(y, m, d, tzinfo=timezone.utc).date() + timedelta(days=1)
    return datetime(nxt.year, nxt.month, nxt.day, tzinfo=timezone.utc)


def latest(points: list[Point]) -> Point | None:
    return points[-1] if points else None


def coverage_matrix(corpus: Corpus) -> dict:
    """Measured counts only. Event-day counts are not the same thing as rows visible in that decade."""
    out = {}
    for y0 in range(1970, 2030, 10):
        y1 = y0 + 10
        label = f"{y0}s"

        def n_obs(pts, y0=y0, y1=y1):
            return sum(1 for p in pts if y0 <= int(p.obs[:4]) < y1)

        def n_pub(pts, y0=y0, y1=y1):
            return sum(1 for p in pts if y0 <= p.pub.year < y1)

        sql_days = {g.sql for g in corpus.gdelt if y0 <= int(g.sql[:4]) < y1}
        pub_rows = sum(1 for g in corpus.gdelt if y0 <= g.pub.year < y1)
        out[label] = {
            "mkt_months": n_obs(corpus.mkt),
            "cpi_months": n_obs(corpus.cpi),
            "ust_days": n_obs(corpus.ust),
            "fx_days": n_obs(corpus.fx),
            "gdelt_event_days": len(sql_days),
            "gdelt_buckets_published": pub_rows,
            "mkt_publications": n_pub(corpus.mkt),
        }
    return out
