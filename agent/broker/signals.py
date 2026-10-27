"""Target weights for ALPACA-PAPER-001 from the newest report-v3 decisions (PAPER-v3-001 ledger, read-only).

Mapping (D-101):
  * every OPEN position of PAPER-v3-001 is a target; its weight = the half-Kelly/capped weight the report computed
    (`sizing.final_weight`, else `sizing.weight`) — the report already applies D-093/D-096; we re-check caps;
  * BASKET:H-EV3M (dev_supported, 5%) -> pre-registered subset BASKET_N names (protocol
    docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md): walk the stored members in screen-rank order (buyback/assets,
    descending), skip names that are not active+tradable on Alpaca or have no IEX reference price or price < $5,
    keep the first BASKET_N, equal weight (5% / N each);
  * Binance pairs map to Alpaca USD pairs (ETHUSDT -> ETH/USD, BTCUSDT -> BTC/USD);
  * a position exited in PAPER-v3-001 disappears from the targets -> sold (unless the same-day rule blocks it)."""
from __future__ import annotations

from pathlib import Path

from ..paper.ledger import PaperLedger
from ..paper import sizing as SZ

REPO = Path(__file__).resolve().parents[2]
BASKET_N = 25           # 30 orders/day cap - 3 exploratory sleeves - 2 spare (retries/sells)
MIN_PX = 5.0
CRYPTO = {"ETHUSDT": "ETH/USD", "BTCUSDT": "BTC/USD", "SOLUSDT": "SOL/USD"}


def newest_v3_report(root: Path = REPO):
    rs = sorted((root / "reports/daily_v3").glob("20*.md"))
    return rs[-1] if rs else None


def alpaca_symbol(asset: str) -> str:
    return CRYPTO.get(asset, asset)


def raw_targets(paper_ledger: PaperLedger | None = None):
    pl = paper_ledger or PaperLedger()
    st = pl.state()
    out = []
    for pid, p in st["positions"].items():
        sz = p.get("sizing") or {}
        w = sz.get("final_weight", sz.get("weight"))
        if w is None:
            w = p["eur_amount"] / st["open"]["notional_eur"]
        tier = p.get("label", "exploratory")
        out.append({"position_id": pid, "asset": p["asset"], "tier": tier, "weight": float(w), "decision_date": p.get("decision_date"),
                    "thesis": p.get("thesis"), "grade": p.get("grade"), "members": p.get("members"),
                    "signal_ref": {"ledger": "PAPER-v3-001", "entry_hash": p["entry_hash"], "index": p["index"]}})
    return out


def expand(raw, asset_info: dict, ref_prices: dict, n_basket: int = BASKET_N, brake: bool = False, caps: dict | None = None):
    """raw targets -> per-symbol targets [{symbol, tier, weight, thesis_id, signal_ref, rank?}] + notes.
    asset_info[symbol] = Alpaca asset dict; ref_prices[symbol] = (price, source)."""
    targets, notes = [], []
    expl = {}
    caps = caps or SZ.CAPS
    for r in raw:
        if r["asset"].startswith("BASKET:"):
            w = min(r["weight"], caps.get(r["tier"], 0.0))
            chosen, skipped = [], []
            for rank, m in enumerate(r["members"] or [], 1):
                s = m["symbol"]
                a, px = asset_info.get(s) or {}, (ref_prices.get(s) or (None, ""))[0]
                why = None
                if not a or a.get("status") != "active" or not a.get("tradable"):
                    why = "not active/tradable on Alpaca"
                elif px is None:
                    why = "no IEX reference price"
                elif px < MIN_PX:
                    why = f"price < ${MIN_PX:.0f}"
                if why:
                    skipped.append({"symbol": s, "rank": rank, "reason": why})
                    continue
                chosen.append((rank, s))
                if len(chosen) == n_basket:
                    break
            for rank, s in chosen:
                targets.append({"symbol": s, "tier": r["tier"], "weight": w / len(chosen), "thesis_id": "H-EV3M", "rank": rank,
                                "basket": r["asset"], "signal_ref": r["signal_ref"]})
            notes.append({"basket": r["asset"], "members_total": len(r["members"] or []), "chosen": len(chosen), "skipped": skipped,
                          "weight_total": w})
        else:
            s = alpaca_symbol(r["asset"])
            w = min(r["weight"], SZ.CAPS.get(r["tier"], 0.0))
            if r["tier"] == "exploratory":
                expl[s] = w
            targets.append({"symbol": s, "tier": r["tier"], "weight": w, "thesis_id": r["thesis"], "signal_ref": r["signal_ref"]})
    scaled = SZ.scale_exploratory(expl)
    for t in targets:
        if t["symbol"] in scaled:
            t["weight"] = scaled[t["symbol"]]
        if brake:
            t["weight"] *= 0.5
    return targets, notes
