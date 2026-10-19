"""Point-in-time data access with a leakage guard.

PointInTimeStore holds observations (including revisions: same key, later
publication_time). A view at simulation time t returns, for each key, the
latest version whose publication_time <= t. Asking a view for anything with
publication_time > t raises LeakageError; it never returns it."""
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime


class LeakageError(Exception):
    pass


def _dt(s):
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        raise ValueError(f"naive timestamp {s!r}")
    return d


class PointInTimeStore:
    def __init__(self, observations=()):
        self._by_key = defaultdict(list)   # key -> [(pub_dt, obs)] sorted by pub
        for o in observations:
            self.add(o)

    def add(self, o):
        lst = self._by_key[o.key]
        lst.append((_dt(o.publication_time), o))
        lst.sort(key=lambda x: x[0])

    def view(self, sim_time: str) -> "PointInTimeView":
        return PointInTimeView(self, _dt(sim_time))


class PointInTimeView:
    def __init__(self, store: PointInTimeStore, t: datetime):
        self._s, self.t = store, t
        self.access_log = []

    def get(self, series_id, field, observation_time):
        key = (series_id, field, observation_time)
        versions = self._s._by_key.get(key)
        if not versions:
            raise KeyError(key)
        pubs = [p for p, _ in versions]
        i = bisect_right(pubs, self.t)
        if i == 0:
            raise LeakageError(f"{key} first published {pubs[0].isoformat()} > simulation time {self.t.isoformat()}")
        o = versions[i - 1][1]
        self.access_log.append((key, o.publication_time))
        return o

    def history(self, series_id, field):
        """All observations of a series available at t (latest vintage each), sorted by observation_time."""
        out = []
        for (sid, fld, ot), versions in self._s._by_key.items():
            if sid != series_id or fld != field:
                continue
            avail = [o for p, o in versions if p <= self.t]
            if avail:
                out.append(avail[-1])
        out.sort(key=lambda o: _dt(o.observation_time))
        for o in out:
            assert _dt(o.publication_time) <= self.t  # defensive: guard must hold
        return out

    def latest(self, series_id, field):
        h = self.history(series_id, field)
        if not h:
            raise LeakageError(f"no {series_id}/{field} available at {self.t.isoformat()}")
        return h[-1]
