"""Multi-currency simulator wrapper: FX conversion is point in time, attribution adds up, stale FX refused."""
import unittest

from agent.backtest import multicurrency as MC
from agent.backtest.costs import CostModel
from agent.backtest.fx import StaleFX
from agent.core.observations import Observation
from agent.core.pit import PointInTimeStore

DAYS = ["2026-03-02", "2026-03-03", "2026-03-04", "2026-03-05"]
T = [f"{d}T21:00:00+00:00" for d in DAYS]                       # US close


def px(sid, t, v, ccy, pub=None):
    return Observation(sid, "close", v, ccy, ccy, "daily", t, pub or t, t, None, "fixture", None)


def fx(d, v, pub_hour=15):
    ot = f"{d}T14:00:00+00:00"
    return Observation("FX:EURUSD", "ecb_reference_rate", v, "USD_per_EUR", "USD", "daily", ot,
                       f"{d}T{pub_hour:02d}:00:00+00:00", ot, None, "fixture", None)


def buy_and_hold(view, t, w):
    return {"SPYUSD": 0.5, "EUROBOND": 0.5} if t == T[0] else None


class MultiCurrency(unittest.TestCase):
    def setUp(self):
        self.prices = PointInTimeStore([px("SPYUSD", t, 100.0, "USD") for t in T] +
                                       [px("EUROBOND", t, 50.0, "EUR") for t in T])
        self.fx = PointInTimeStore([fx(d, r) for d, r in zip(DAYS, [1.10, 1.10, 1.21, 1.21])])

    def run_(self, fxs=None, prices=None, **kw):
        return MC.run(prices or self.prices, fxs or self.fx, {"SPYUSD": "USD", "EUROBOND": "EUR"}, "EUR",
                      {"USD": "FX:EURUSD"}, T, buy_and_hold, CostModel(), **kw)

    def test_flat_usd_asset_loses_when_usd_weakens(self):
        r = self.run_()
        # fill at T[1] (next bar); USD leg 0.5 of equity; EUR/USD 1.10 -> 1.21 on day 3 => USD leg -1/11
        self.assertAlmostEqual(r.sim.equity[-1], 1 + 0.5 * (1.10 / 1.21 - 1), places=12)
        a = r.attribution[1]["SPYUSD"]
        self.assertAlmostEqual(a["local"], 0.0)
        self.assertAlmostEqual(a["fx"], 1.10 / 1.21 - 1)
        self.assertAlmostEqual((1 + a["local"]) * (1 + a["fx"]) - 1, a["base"])
        self.assertAlmostEqual(r.attribution[1]["EUROBOND"]["base"], 0.0)
        self.assertAlmostEqual(sum(r.exposure[1].values()), 1.0)
        self.assertAlmostEqual(r.exposure[0]["USD"], 0.5)                  # at fill
        self.assertAlmostEqual(r.exposure[1]["USD"], (0.5 * 1.10 / 1.21) / (0.5 + 0.5 * 1.10 / 1.21))   # drifts after FX move

    def test_derived_prices_are_labelled_model_estimates(self):
        st, used = MC.to_base_store(self.prices, self.fx, {"SPYUSD": "USD", "EUROBOND": "EUR"}, "EUR", {"USD": "FX:EURUSD"})
        o = st.view(T[2]).get("SPYUSD", "close", T[2])
        self.assertEqual((o.kind, o.model_version, o.currency), ("model_estimate", MC.MODEL, "EUR"))
        self.assertAlmostEqual(o.value, 100 / 1.21)
        self.assertEqual(st.view(T[2]).get("EUROBOND", "close", T[2]).kind, "observed")

    def test_fx_published_after_price_is_not_used(self):
        # the 2026-03-04 rate is (artificially) published after the US close -> previous day's rate must be used
        late = PointInTimeStore([fx(d, r, 23 if d == DAYS[2] else 15) for d, r in zip(DAYS, [1.10, 1.10, 1.21, 1.21])])
        st, used = MC.to_base_store(self.prices, late, {"SPYUSD": "USD"}, "EUR", {"USD": "FX:EURUSD"})
        self.assertEqual(used[("SPYUSD", DAYS[2])]["fx_date"], DAYS[1])
        self.assertAlmostEqual(st.view(T[2]).get("SPYUSD", "close", T[2]).value, 100 / 1.10)

    def test_stale_or_missing_fx_refused(self):
        sparse = PointInTimeStore([fx(DAYS[0], 1.10)])
        far = [f"2026-03-{d:02d}T21:00:00+00:00" for d in (2, 9)]
        prices = PointInTimeStore([px("SPYUSD", t, 100.0, "USD") for t in far])
        with self.assertRaises(StaleFX):
            MC.to_base_store(prices, sparse, {"SPYUSD": "USD"}, "EUR", {"USD": "FX:EURUSD"})
        with self.assertRaises(StaleFX):
            MC.to_base_store(self.prices, self.fx, {"SPYUSD": "JPY"}, "EUR", {"USD": "FX:EURUSD"})

    def test_single_currency_equivalence(self):
        # all-EUR portfolio through the wrapper == direct simulator run (wrapper is neutral when no FX is involved)
        from agent.backtest import simulator
        prices = PointInTimeStore([px("A", t, v, "EUR") for t, v in zip(T, [10, 11, 12, 11.5])])
        strat = lambda v, t, w: {"A": 1.0} if t == T[0] else None
        r = MC.run(prices, self.fx, {"A": "EUR"}, "EUR", {}, T, strat, CostModel(commission_bps=5))
        d = simulator.run(prices, T, ["A"], strat, CostModel(commission_bps=5))
        self.assertEqual(r.sim.equity, d.equity)
