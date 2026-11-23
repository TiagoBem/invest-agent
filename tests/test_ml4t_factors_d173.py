"""D-173: ML4T factor plan -- pre-registration integrity, point-in-time signals, evaluation pieces, shadow gate."""
import json
import math
import random

import tempfile
import unittest
from pathlib import Path

from agent.hypotheses import catalogue_ml4t as C
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import ml4t_factors as F, px_monthly as M


def approx(x, rel=1e-9):
    return _Approx(x, rel)


class _Approx:
    def __init__(self, x, rel):
        self.x, self.rel = x, rel

    def __eq__(self, o):
        return math.isclose(o, self.x, rel_tol=self.rel, abs_tol=1e-12)

    __hash__ = None


class FakePanel:
    def __init__(self, n_names=80, n_months=40, seed=1, beta=0.0):
        rng = random.Random(seed)
        self.days = [f"{2017 + m // 12}-{m % 12 + 1:02d}-28" for m in range(n_months)]
        self.keys = [str(1000 + i) for i in range(n_names)]
        self.elig = {d: {k: f"S{k}" for k in self.keys} for d in self.days}
        self.keysym = self.elig
        self.quality = {k: rng.gauss(0, 1) for k in self.keys}
        self.rets, self.prices = {k: {} for k in self.keys}, {}
        for j, d in enumerate(self.days):
            self.prices[d] = {}
            for k in self.keys:
                if j:
                    self.rets[k][d] = beta * self.quality[k] + rng.gauss(0, 0.05)
                c = 20 + rng.random()
                self.prices[d][f"S{k}"] = {"open": c * (1 + rng.gauss(0, 0.01)), "high": c * 1.02, "low": c * 0.98, "close": c,
                                           "volume": 1e5 * (1 + rng.random()), "vwap": c, "trades": 100}
        self.rets["SYM:SPY"] = {d: 0.01 for d in self.days[1:]}
        self.last_seen = {k: self.days[-1] for k in self.keys}

        class _Sh:
            def asof(self_, k, d):
                return 1e6
        self.shares = _Sh()

    def next_ret(self, key, i, delist=None):
        return self.rets.get(key, {}).get(self.days[i + 1]) if i + 1 < len(self.days) else None



class TestML4T(unittest.TestCase):
    def test_catalogue_frozen_and_registered(self):
        assert len(C.SPECS) == 12 and C.N_TRIALS == 24 and C.PLAN["dsr_n_trials"] == 221
        assert all(len(s.grid()) == 2 for s in C.SPECS)
        reg = HypothesisRegistry(M.EP.Path(__file__).resolve().parents[1] / "studies/hypotheses/registry.jsonl")
        plan = [e for e in reg.entries() if e["record_type"] == "plan" and e.get("plan_id") == C.PLAN["plan_id"]]
        assert len(plan) == 1
        for s in C.SPECS:
            rec = reg.spec(s.hypothesis_id)
            assert rec and rec["digest"] == s.digest(), "spec changed after pre-registration: needs a new id"
            assert rec["index"] > plan[0]["index"]
            first_trial = [e for e in reg.trials(s.hypothesis_id)]
            assert all(e["index"] > rec["index"] for e in first_trial)


    def test_register_script_idempotent(self):
        tmp_path = Path(tempfile.mkdtemp())
        import scripts.ml4t_register as R
        p = tmp_path / "reg.jsonl"
        a = R.main(p)
        b = R.main(p)
        assert [x["index"] for x in a] == [x["index"] for x in b]
        assert sum(e["record_type"] == "plan" for e in HypothesisRegistry(p).entries()) == 1


    def test_price_signals_use_only_past_data(self):
        P = FakePanel()
        sigs = {f: getattr(F, f)(P) for f in ("vol12", "amihud3", "vshock6", "high52", "alpha101", "alpha33", "alpha12", "alpha41")}
        i = 20
        d = P.days[i]
        base = {f: dict(s[d]) for f, s in sigs.items()}
        # perturb every future return and bar: signals at d must not change
        for k in P.keys:
            for dd in P.days[i + 1:]:
                P.rets[k][dd] = 9.9
                P.prices[dd][f"S{k}"].update(close=999.0, volume=1.0)
        for f in sigs:
            assert getattr(F, f)(P)[d] == base[f], f


    def test_signal_definitions(self):
        P = FakePanel(n_names=3, n_months=14)
        d, k = P.days[13], P.keys[0]
        b = P.prices[d][f"S{k}"]
        assert F.alpha101(P)[d][k] == approx((b["close"] - b["open"]) / ((b["high"] - b["low"]) + 0.001))
        assert F.alpha33(P)[d][k] == approx(b["open"] / b["close"] - 1)
        assert F.alpha41(P)[d][k] == approx(((b["high"] * b["low"]) ** 0.5 - b["vwap"]) / b["close"])
        r = [P.rets[k][P.days[j]] for j in range(2, 14)]
        assert F.vol12(P)[d][k] == approx(__import__("statistics").pstdev(r))
        lv = [sum(math.log1p(x) for x in r[1:j + 2]) for j in range(11)]
        assert F.high52(P)[d][k] == approx(math.exp(lv[-1] - max(0.0, max(lv))))


    def test_fundamental_rows_point_in_time(self):
        tmp_path = Path(tempfile.mkdtemp())
        import gzip
        ann = tmp_path / "a.jsonl.gz"; gp = tmp_path / "g.jsonl.gz"
        facts = {"NetIncomeLoss": [["2019-01-01", "2019-12-31", 10, "2020-03-01", "10-K", "a"],
                                   ["2019-01-01", "2019-12-31", 7, "2021-03-01", "10-K", "b"]],
                 "NetCashProvidedByUsedInOperatingActivities": [["2019-01-01", "2019-12-31", 4, "2020-03-01", "10-K", "a"]],
                 "Assets": [[None, "2019-12-31", 200, "2020-03-01", "10-K", "a"], [None, "2018-12-31", 100, "2019-03-01", "10-K", "c"]],
                 "Revenues": [["2019-01-01", "2019-12-31", 50, "2020-03-01", "10-K", "a"]]}
        with gzip.open(ann, "wt") as f:
            f.write(json.dumps({"cik": 1, "facts": facts}) + "\n")
        with gzip.open(gp, "wt") as f:
            f.write(json.dumps({"cik": 1, "facts": {"CostOfRevenue": [["2019-01-01", "2019-12-31", 20, "2020-03-01", "10-K", "a"]]}}) + "\n")
        rows = F.fundamental_rows(ann, gp)
        (avail, r), = [x for x in rows["1"] if x[1]["end"] == "2019-12-31"]
        assert avail == "2020-03-02" and r["ni"] == 10 and r["assets_prev"] == 100 and r["gp"] == 30  # restatement filed 2021 ignored
        assert F._latest(rows["1"], "2020-03-01") is None or F._latest(rows["1"], "2020-03-01")["end"] != "2019-12-31"
        assert F._latest(rows["1"], "2020-03-02")["end"] == "2019-12-31"


    def test_brier_detects_signal_and_not_noise(self):
        good = FakePanel(n_names=120, n_months=50, seed=3, beta=0.03)
        sig = {d: dict(good.quality) for d in good.days}
        b = F.brier_oos(good, sig, +1, n_boot=200)
        assert b["bss_vs_clim"] > 0.01 and b["boot_p_one_sided"] < 0.05
        noise = FakePanel(n_names=120, n_months=50, seed=4, beta=0.0)
        rng = random.Random(9)
        sig = {d: {k: rng.random() for k in noise.keys} for d in noise.days}
        b = F.brier_oos(noise, sig, +1, n_boot=200)
        assert b["bss_vs_clim"] < 0.005


    def test_placebo_and_walk_forward(self):
        P = FakePanel(n_names=120, n_months=50, seed=5, beta=0.03)
        sig = {d: dict(P.quality) for d in P.days}
        s5 = M.net(M.spread_portfolio(P, sig, 5, +1), 25)
        s10 = M.net(M.spread_portfolio(P, sig, 10, +1), 25)
        assert F.placebo(P, sig, 5, s5, n=100)["p"] < 0.05
        wf = F.walk_forward_select({5: s5, 10: s10})
        assert wf["n"] == len(s5) - 24 and wf["nw_t"] > 1.645
        legs = F.leg_summary(F.long_vs_ew(P, sig, 5, +1))
        assert legs["active_vs_ew"]["ann_mean"] > 0 and legs["spy_buy_hold"]["ann_mean"] == approx(0.12)


    def test_shadow_gate_blocks_unpromoted(self):
        tmp_path = Path(tempfile.mkdtemp())
        from agent.evaluation import factor_channels as FC
        p = tmp_path / "c.json"
        p.write_text(json.dumps({"plan": "X", "candidates": [
            {"hypothesis_id": "H-A", "config": {}, "status": "shadow_candidate", "gates": {"G1": True, "G2": True}},
            {"hypothesis_id": "H-B", "config": {}, "status": "shadow_candidate", "gates": {"G1": True, "G2": False}},
            {"hypothesis_id": "H-C", "config": {}, "status": "rejected", "gates": {"G1": True}}]}))
        got = FC.eligible_channels([p])
        assert [c["hypothesis_id"] for c in got] == ["H-A"]
        blk = FC.packet_block([p])
        assert blk["mode"] == "shadow" and blk["tradable"] is False and [c["hypothesis_id"] for c in blk["channels"]] == ["H-A"]
        assert FC.packet_block([tmp_path / "missing.json"])["channels"] == []
