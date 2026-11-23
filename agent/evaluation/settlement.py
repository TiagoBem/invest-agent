"""Settlement fallback while IEX HIST is withdrawn (D-175): two Alpaca feeds in memory, derived labels only.

Diagnosis (22 Nov 2026): `https://iextrading.com/api/1.0/hist` answers HTTP 403 (nginx) since ~10 Nov; the cached
index ends 2026-11-09. IEX's official market-data page (https://iextrading.com/trading/market-data/, read 22 Nov)
now says "Historical PCAP data is not currently available for direct download. For questions, please contact Market
Operations [contact on IEX page]." The withdrawal is deliberate, so it is not worked around (no direct bucket
reads); the IEX path stays in place and resumes by itself if the index returns (see `iex_hist_status`).

Fallback (approved sources only, docs/DATA_SOURCES_AND_LICENSES.md):
  * Alpaca Market Data, Basic plan, via the authorised paper account (D-102): IN MEMORY ONLY. Nothing from Alpaca is
    written except derived quantities (direction label, return in basis points, feed gap in basis points), the same
    treatment as the SPY benchmark returns of D-119. No price, OHLC value or series is persisted.
  * A label is accepted only when two feeds agree: SIP (consolidated) and IEX (venue), both bars dated exactly the
    settlement session (stale check), closes within MAX_FEED_GAP_BPS of each other, and the same sign of the return
    vs the reference with |return| >= FLAT_BPS on both. Disagreement, a stale or missing bar, or a flat day leaves
    the forecast open (never guessed).
  * Same-vendor feeds are not fully independent: every such settle carries `settle_quality: alpaca_two_feed` and is
    later cross-checked against SEC fails-to-deliver official closes (public domain, D-095) where the thesis has a
    persisted reference price (`crosscheck_ftd`), appending `crosscheck` rows (agree / dispute / not_checkable).
    A disputed settle is excluded from the board by `bot_board.board`; nothing is rewritten.
  * Sessions are settled only after they closed: date < today (Europe/Lisbon).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LISBON = ZoneInfo("Europe/Lisbon")
FLAT_BPS = 1.0
MAX_FEED_GAP_BPS = 50.0
QUALITY = "alpaca_two_feed"
IEX_NOTE = ("IEX market-data page (read 2026-11-22): 'Historical PCAP data is not currently available for direct "
            "download. For questions, please contact Market Operations [contact on IEX page].'")


def iex_hist_status(timeout: int = 20, opener=urllib.request.urlopen) -> dict:
    """Probe the official IEX HIST index once. ok=True means the normal IEX path works again."""
    from agent.prices.iex_hist import INDEX_URL
    req = urllib.request.Request(INDEX_URL, headers={"User-Agent": "invest-agent research"})
    try:
        with opener(req, timeout=timeout) as r:
            return {"ok": True, "http_status": getattr(r, "status", 200), "url": INDEX_URL}
    except urllib.error.HTTPError as e:
        return {"ok": False, "http_status": e.code, "url": INDEX_URL, "note": IEX_NOTE}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "http_status": None, "url": INDEX_URL, "error": f"{type(e).__name__}: {e}"}


def _today() -> date:
    return datetime.now(LISBON).date()


class TwoFeedSettler:
    """Callable fallback for bot_board.settle. `data_factory(feed)` returns an object with stock_bars()."""

    def __init__(self, data_factory=None, today: date | None = None):
        if data_factory is None:
            from agent.broker.market_data import AlpacaData
            data_factory = lambda feed: AlpacaData(feed=feed)  # noqa: E731
        self._factory = data_factory
        self._clients: dict = {}
        self._bars: dict = {}
        self.today = today or _today()
        self.log: list[dict] = []

    def _series(self, feed: str, d0: str, d1: str, symbol: str) -> list[dict] | None:
        """Daily bars for sessions d0..d1 on one feed; None unless the first bar is dated d0 and the last d1."""
        key = (feed, d0, d1, symbol)
        if key not in self._bars:
            try:
                cli = self._clients.setdefault(feed, self._factory(feed))
                end = (date.fromisoformat(d1) + timedelta(days=1)).isoformat()
                bars = [b for b in (cli.stock_bars([symbol], d0, end) or {}).get(symbol) or []
                        if d0 <= str(b.get("t", ""))[:10] <= d1]
                bars.sort(key=lambda b: str(b.get("t")))
                ok = bars and str(bars[0]["t"])[:10] == d0 and str(bars[-1]["t"])[:10] == d1  # stale check
                self._bars[key] = bars if ok else None
            except Exception as e:  # noqa: BLE001 - missing creds / network: stay open
                self.log.append({"symbol": symbol, "date": d0, "feed": feed, "error": type(e).__name__})
                self._bars[key] = None
        return self._bars[key]

    @staticmethod
    def horizon_day(f: dict) -> str:
        """Last session of the thesis: the date of `target_horizon` when it parses and is later, else the day itself."""
        h = str(f.get("target_horizon") or "")[:10]
        try:
            date.fromisoformat(h)
        except ValueError:
            return f["date"]
        return h if h > f["date"] else f["date"]

    def _pair(self, f: dict):
        d, symbol = f["date"], f.get("symbol") or ""
        if not symbol:
            return None, "no equity symbol (not a bar-settled thesis)"
        h = self.horizon_day(f)
        if date.fromisoformat(h) >= self.today:
            return None, f"horizon session {h} not closed"
        s, i = self._series("sip", d, h, symbol), self._series("iex", d, h, symbol)
        if not s or not i:
            return None, "missing or stale bar on one feed"
        gap = abs(float(i[-1]["c"]) / float(s[-1]["c"]) - 1) * 1e4
        if gap > MAX_FEED_GAP_BPS:
            return None, f"feed closes differ by {gap:.0f} bp"
        return (s, i, gap), ""

    def thesis(self, f: dict) -> dict | None:
        """-> {'up': bool, 'source': str, 'quality': str, derived fields} or None (stays open).
        Up = close of the horizon session vs ref_price (or the first session's open)."""
        pr, why = self._pair(f)
        if pr is None:
            self.log.append({"fid": f.get("fid"), "open_reason": why})
            return None
        s, i, gap = pr
        ref = f.get("ref_price")
        rs = (float(s[-1]["c"]) / float(ref or s[0]["o"]) - 1) * 1e4
        ri = (float(i[-1]["c"]) / float(ref or i[0]["o"]) - 1) * 1e4
        if min(abs(rs), abs(ri)) < FLAT_BPS or (rs > 0) != (ri > 0):
            self.log.append({"fid": f.get("fid"), "open_reason": "flat or feeds disagree on direction"})
            return None
        h = self.horizon_day(f)
        span = f["date"] if h == f["date"] else f"{f['date']}..{h}"
        return {"up": rs > 0, "quality": QUALITY, "ret_bps_sip": round(rs, 1), "ret_bps_iex": round(ri, 1),
                "feed_gap_bps": round(gap, 1), "ref": "ref_price" if ref else "open",
                "source": (f"Alpaca SIP+IEX day bars {span} in memory (D-102, derived only): close vs "
                           f"{'ref_price' if ref else 'open'} {rs:+.1f} bp SIP / {ri:+.1f} bp IEX, feed gap "
                           f"{gap:.1f} bp (not traded)")}

    def levels(self, f: dict, levels_outcome) -> dict | None:
        """Target-before-invalidation walked session by session on both feeds; accepted only when both agree.
        Neither level by the horizon session -> y=0 (target not hit within the horizon)."""
        pr, why = self._pair(f)
        if pr is None:
            self.log.append({"fid": f.get("fid"), "open_reason": why})
            return None
        s, i, gap = pr
        outs = []
        for bars in (s, i):
            ref = float(f.get("ref_price") or bars[0]["o"])
            res = {"y": 0, "result": "neither_by_horizon"}
            for b in bars:
                o = levels_outcome(ref, float(b["h"]), float(b["l"]), float(b["c"]), f.get("direction") or "long",
                                   float(f["target_price"]), float(f["invalidation"]), None)
                if o["y"] is not None:
                    res = {"y": o["y"], "result": o["result"]}
                    break
            outs.append(res)
        if outs[0] != outs[1]:
            self.log.append({"fid": f.get("fid"), "open_reason": "feeds disagree on levels"})
            return None
        return {"y": outs[0]["y"], "result": outs[0]["result"], "quality": QUALITY,
                "reason": (f"Alpaca SIP+IEX day bars {f['date']}..{self.horizon_day(f)} in memory (D-102, derived "
                           f"only), both feeds agree")}


# ------------------------------------------------------------------ SEC FTD second-source cross-check
def crosscheck_ftd(base: Path, closes: dict | None = None) -> list[dict]:
    """Cross-check alpaca_two_feed thesis settles with a persisted ref_price against SEC FTD official closes.

    `closes`: {settle_date: {symbol: prev_close}} (default: agent.prices.sec_ftd for the needed months). The close of
    session D appears on the next FTD settlement date > D. Returns new `crosscheck` rows (not yet appended)."""
    from agent.evaluation.bot_board import read_ledger
    rows = read_ledger(base)
    fc = {r["fid"]: r for r in rows if r.get("kind") == "forecast"}
    done = {r["fid"] for r in rows if r.get("kind") == "crosscheck"}
    todo = [r for r in rows if r.get("kind") == "settle" and r.get("settle_quality") == QUALITY
            and r["fid"] not in done]
    if not todo:
        return []
    if closes is None:
        from agent.prices.sec_ftd import closes_for_months
        closes = closes_for_months({fc[r["fid"]]["date"][:7] for r in todo if r["fid"] in fc})
    out = []
    for s in todo:
        f = fc.get(s["fid"]) or {}
        ref, sym, d = f.get("ref_price"), f.get("symbol"), f.get("date")
        if not ref or not sym or not d:
            out.append({"kind": "crosscheck", "fid": s["fid"], "result": "not_checkable",
                        "reason": "no persisted reference price (settled vs feed open)"})
            continue
        nxt = sorted(k for k in closes if k > d and sym in closes[k])
        if not nxt:
            continue  # FTD file not published yet or symbol not in it: try again later
        c = float(closes[nxt[0]][sym])
        up = c > float(ref)
        y_up = s.get("y_thesis_up_side")
        exp = bool(y_up) if f.get("direction") != "short" else (not bool(y_up))
        out.append({"kind": "crosscheck", "fid": s["fid"], "source": f"SEC FTD settlement {nxt[0]} prev_close",
                    "result": "agree" if up == exp else "dispute"})
    return out


def disputed(rows: list[dict]) -> set:
    return {r["fid"] for r in rows if r.get("kind") == "crosscheck" and r.get("result") == "dispute"}
