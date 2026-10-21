"""Survivorship-safe universe: securities as they existed at a date, including later-delisted ones, and a CIK -> symbol
map with validity ranges (tickers are reused and renamed; a CIK maps to different symbols over time).
Sources (when a provider is approved): provider listings with delisted=1, SEC company_tickers.json (CURRENT map only:
survivorship-biased, used only as a cross-check), provider rename history. Gaps are explicit, never guessed."""
from bisect import bisect_right
from dataclasses import dataclass


@dataclass(frozen=True)
class SymbolSpan:
    cik: int
    symbol: str
    start: str      # first date the symbol referred to this CIK
    end: str        # last date (inclusive); "9999-12-31" if current
    source: str


class SymbolMap:
    def __init__(self, spans):
        self.by_cik = {}
        for s in sorted(spans, key=lambda s: (s.cik, s.start)):
            lst = self.by_cik.setdefault(s.cik, [])
            if lst and s.start <= lst[-1].end:
                raise ValueError(f"overlapping symbol spans for CIK {s.cik}: {lst[-1].symbol} / {s.symbol}")
            lst.append(s)

    def symbol_at(self, cik, date):
        lst = self.by_cik.get(int(cik), [])
        i = bisect_right([s.start for s in lst], date) - 1
        return lst[i].symbol if i >= 0 and lst[i].end >= date else None

    def coverage(self, events):
        """events: [{cik, avail_date}] -> share mappable (report this; never drop silently)."""
        n = sum(1 for e in events if self.symbol_at(e["cik"], e["avail_date"]))
        return {"events": len(events), "mapped": n, "share": n / len(events) if events else None}
