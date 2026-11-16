"""D-153: extra PIT model questions (EFFR, CPI vs Cleveland nowcast, 2y / 2s10s / USDJPY vol), nowcast packet block,
per-meeting Polymarket disagreement, dac_close_day runnable without PYTHONPATH."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.historical_sim import brier_levers as BL, d153_questions as DQ, prepare_d153 as PD  # noqa: E402
from agent.evaluation import model_questions as MQ, odds_pool as OP  # noqa: E402
from agent.adapters import nowcasts_d153 as NC  # noqa: E402
from agent.core import contracts as C  # noqa: E402
from agent.debate.day_packet import build_day_packet  # noqa: E402

CACHE = ROOT / "data-cache" / "historical_sim"
HAVE = all((CACHE / "agg" / f).exists() for f in ("pit_ext.json", "cle_nowcast.json"))


def _cle_feed():
    """Two released months and one open month in the chart-feed shape."""
    def month(sub, labels, cpi, core, act=None, act_core=None, rel_idx=None):
        n = len(labels)
        ds = [{"seriesname": "CPI Inflation", "data": [{"value": str(v)} for v in cpi]},
              {"seriesname": "Core CPI Inflation", "data": [{"value": str(v)} for v in core]},
              {"seriesname": "Actual CPI Inflation", "data": [{"value": str(act) if i == rel_idx else ""} for i in range(n)]},
              {"seriesname": "Actual Core CPI Inflation",
               "data": [{"value": str(act_core) if i == rel_idx else ""} for i in range(n)]}]
        cats = [{"label": x} for x in labels] + [{"label": "CPI", "vline": "true"}]
        return {"chart": {"subcaption": sub}, "categories": [{"category": cats}], "dataset": ds}
    return json.dumps([
        month("2025-12", ["12/01", "01/12", "01/13"], [0.2, 0.25, 0.3], [0.2, 0.2, 0.2], 0.3, 0.2, 2),
        month("2026-1", ["01/14", "02/10", "02/11"], [0.3, 0.35, 0.4], [0.25, 0.25, 0.25], 0.5, 0.3, 2),
        month("2026-2", ["02/12", "02/13"], [0.1, 0.12], [0.2, 0.21]),
    ]).encode()


class Cleveland(unittest.TestCase):
    def test_parse_dates_cross_year_and_release(self):
        rows = PD.parse_cleveland(_cle_feed())
        self.assertEqual([r["target"] for r in rows], ["2025-12", "2026-01", "2026-02"])
        self.assertEqual(rows[0]["nowcast_cpi"][0][0], "2025-12-01")
        self.assertEqual(rows[0]["release"], "2026-01-13")
        self.assertEqual(rows[1]["nowcast_cpi"][0][0], "2026-01-14")
        self.assertIsNone(rows[2]["release"])

    def test_questions_use_eve_nowcast_and_previous_print(self):
        rows = PD.parse_cleveland(_cle_feed())
        q = DQ.cle_questions(rows)
        r = q["cpi_mm_accel_cle"]
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["made"], "2026-02-10")      # last nowcast strictly before the 2026-02-11 release
        self.assertEqual(r[0]["settle"], "2026-02-11")
        self.assertEqual(r[0]["y"], 1)                      # 0.5 > 0.3
        self.assertAlmostEqual(r[0]["x"][0], (0.35 - 0.3) * 4)
        self.assertEqual(q["cpi_mm_above_nowcast"][0]["y"], 1)  # 0.5 > 0.35
        qo = DQ.cle_questions(rows, open_tail=True)
        self.assertIsNone(qo["cpi_mm_accel_cle"][-1]["y"])
        self.assertEqual(qo["cpi_mm_accel_cle"][-1]["made"], "2026-02-13")

    def test_cancelled_month_is_not_an_open_row(self):
        rows = PD.parse_cleveland(_cle_feed())
        rows[1] = dict(rows[1], release=None, actual_cpi=None, actual_core=None)   # like Oct 2025 (cancelled)
        rows[2] = dict(rows[2], release="2026-03-11", actual_cpi=0.2, actual_core=0.2)  # a later month was released
        qo = DQ.cle_questions(rows, open_tail=True)
        self.assertEqual([r for r in qo["cpi_mm_accel_cle"] if r["y"] is None], [])

    def test_truncate_hides_future_vintages_and_prints(self):
        c = {"cle": PD.parse_cleveland(_cle_feed()), "cpi": [], "ust10y": []}
        t = BL.truncate(c, "2026-02-10")
        self.assertIsNone(t["cle"][1]["release"])
        self.assertTrue(all(d <= "2026-02-10" for r in t["cle"] for d, _ in r["nowcast_cpi"]))


class Effr(unittest.TestCase):
    def test_label_is_one_bp_move_of_spread(self):
        d, days = date(2020, 1, 1), []
        while len(days) < 120:
            if d.weekday() < 5:
                days.append(d.isoformat())
            d += timedelta(days=1)
        lo = [(x, 1.0) for x in days]
        effr = [(x, 1.08 + (0.01 if i >= 100 else 0.0)) for i, x in enumerate(days)]
        rows = DQ.effr_questions(effr, lo, [])
        by = {r["made"]: r for r in rows}
        self.assertEqual(by[days[95]]["y"], 1)
        self.assertEqual(by[days[80]]["y"], 0)
        self.assertTrue(all(r["settle"] > r["made"] for r in rows))


@unittest.skipUnless(HAVE, "free PIT cache not on disk")
class CorpusPIT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = BL.truncate(BL.load_corpus(CACHE), "2017-12-29")
        cls.qf = BL.question_forecasts(cls.full)

    def test_new_questions_present(self):
        for k in ("effr_move_5d", "cpi_mm_accel_cle", "cpicore_mm_accel_cle", "cpi_mm_above_nowcast",
                  "ust2y_vol_5d", "us2s10s_vol_5d", "usdjpy_vol_5d", "ust10y_vol_5d_cpi"):
            self.assertTrue(self.qf.get(k), k)

    def test_truncation_invariance_new_questions(self):
        cut = "2016-06-30"
        qt = BL.question_forecasts(BL.truncate(self.full, cut))
        for k in ("effr_move_5d", "cpi_mm_accel_cle", "cpicore_mm_accel_cle", "us2s10s_vol_5d", "ust10y_vol_5d_cpi",
                  "usdjpy_vol_5d"):
            full = {r["made"]: r for r in self.qf[k]}
            self.assertTrue(qt[k], k)
            for r in qt[k]:
                self.assertAlmostEqual(r["p"], full[r["made"]]["p"], places=12, msg=(k, r["made"]))
                self.assertAlmostEqual(r["clim"], full[r["made"]]["clim"], places=12, msg=(k, r["made"]))

    def test_d146_rows_unchanged_by_d153(self):
        c = dict(self.full)
        for k in ("cle", "cle_days", "insider", "effr", "fed_target_lo", "usdjpy", "ust30y"):
            c.pop(k, None)
        base = BL.question_forecasts(c)
        for k in ("ust10y_vol_5d", "fed_cut_20d_pool", "eurusd_dir_5d", "cpi_yoy_up"):
            self.assertEqual([(r["made"], r["p"]) for r in base[k]], [(r["made"], r["p"]) for r in self.qf[k]], k)


class LiveGate(unittest.TestCase):
    def test_d153_gaps_do_not_downgrade_status_and_gate_holds(self):
        from tests.test_brier_d148 import _fake_corpus
        c = _fake_corpus()
        as_of = (date.fromisoformat(c["ust10y"][-1][0]) + timedelta(days=1)).isoformat()
        with mock.patch.dict(os.environ, {"INVEST_AGENT_ML_CHANNELS": ""}):
            blk = MQ.live_block(as_of, corpus=c)
        self.assertEqual(blk["status"], "ok")
        self.assertTrue(any("effr_move_5d" in g for g in blk["gaps_d153"]))
        for q, v in blk["questions"].items():
            if v["verdict_vs_climatology"] != "better":
                self.assertEqual(v["p_use"], v["pit_climatology"], q)

    def test_monthly_forecast_settles_on_next_release(self):
        rows = PD.parse_cleveland(_cle_feed())
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            f = {"kind": "forecast", "fid": "cpi_mm_accel_cle:2026-01-14", "question": "cpi_mm_accel_cle",
                 "learner": "cpi_mm_accel_cle", "family": "event", "made": "2026-01-14", "p_use": 0.6, "p_model": 0.6,
                 "p_clim": 0.5, "registered_utc": "2026-01-14T21:00:00+00:00"}
            MQ._append(base, [f])
            fake = {"cpi_mm_accel_cle": [{"made": "2026-02-10", "settle": "2026-02-11", "y": 1}]}
            with mock.patch.object(MQ._bl(), "question_forecasts", return_value=fake):
                st = MQ.settle(base, corpus={"cle": rows})
            self.assertEqual(st["settled"], 1)
            s = [r for r in MQ.read_ledger(base) if r["kind"] == "settle"][0]
            self.assertEqual(s["settle_obs"], "2026-02-11")
            self.assertTrue(s["pit_ok"])


class NowcastBlock(unittest.TestCase):
    def test_cutoff_filters_vintages(self):
        with tempfile.TemporaryDirectory() as td:
            agg = Path(td) / "agg"
            agg.mkdir()
            (agg / "gdpnow.json").write_text(json.dumps({"vintages": [
                {"date": "2026-11-02", "quarter_end": "2026-12-31", "gdp": 3.2},
                {"date": "2026-11-10", "quarter_end": "2026-12-31", "gdp": 9.9}]}))
            (agg / "cle_nowcast.json").write_text(json.dumps({"rows": PD.parse_cleveland(_cle_feed())}))
            b, outs, gaps = NC.build("2026-02-12T09:00:00+00:00", cache=Path(td))
            ids = {o["output_id"]: o for o in outs}
            self.assertNotIn("T:nowcast:gdpnow:2026q4", ids)   # no vintage on or before the cutoff
            self.assertEqual(ids["T:nowcast:cle:cpi_mm:2026-02"]["value"], 0.1)  # 02/12 vintage
            self.assertEqual(ids["T:nowcast:cle:cpi_mm_prev_print:2026-01"]["value"], 0.5)
            self.assertTrue(all(o["meta"]["is_probability"] is False for o in outs))
            b2, outs2, _ = NC.build("2026-11-05T09:00:00+00:00", cache=Path(td))
            self.assertEqual({o["output_id"]: o["value"] for o in outs2}["T:nowcast:gdpnow:2026q4"], 3.2)

    def test_contracts_registered_without_redistribution(self):
        for sid in ("frb_atlanta_gdpnow", "frb_cleveland_nowcast"):
            c = C.get(sid)
            self.assertTrue(c.allowed_storage)
            self.assertFalse(c.allowed_redistribution)

    def test_packet_carries_nowcast_keys(self):
        fe = {"nowcasts": {"schema": "d153_nowcasts/1"}}
        bundle = {"tool_outputs": [{"output_id": "T:nowcast:gdpnow:2026q4", "value": 3.4, "unit": "pct_saar"}]}
        pk = build_day_packet({"as_of": "2026-11-09", "free_evidence": fe}, bundle)
        self.assertEqual(pk["evidence_keys"]["nowcasts"], ["T:nowcast:gdpnow:2026q4"])
        self.assertEqual(pk["nowcasts"]["outputs"][0]["value"], 3.4)


class Disagreement(unittest.TestCase):
    def test_per_meeting_fed_only(self):
        mq = {"questions": {"fed_cut_20d_pool": {"p_use": 0.2, "made": "2026-11-06"},
                            "fed_hike_20d_pool": {"p_use": 0.1, "made": "2026-11-06"}}}
        odds = [
            {"output_id": "T:odds:polymarket:fed:2026-12:cut25", "value": 0.30, "unit": "probability"},
            {"output_id": "T:odds:polymarket:fed:2026-12:cut50p", "value": 0.05, "unit": "probability"},
            {"output_id": "T:odds:polymarket:fed:2027-01:cut25", "value": 0.40, "unit": "probability"},
            {"output_id": "T:odds:polymarket:ecb:2026-12:cut25", "value": 0.90, "unit": "probability"},
            {"output_id": "T:odds:polymarket:fed:2026-12:hike25", "value": 0.02, "unit": "probability"},
        ]
        rows = OP.polymarket_model_disagreement(odds, mq)
        cut = {(r["meeting"]): r for r in rows if r["side"] == "cut"}
        self.assertEqual(set(cut), {"2026-12", "2027-01"})
        self.assertAlmostEqual(cut["2026-12"]["market_p"], 0.35)       # within one meeting only
        self.assertAlmostEqual(cut["2027-01"]["market_p"], 0.40)       # never added to December
        self.assertTrue(cut["2026-12"]["in_model_window"])
        self.assertFalse(cut["2027-01"]["in_model_window"])
        self.assertTrue(all(r["bank"] == "fed" for r in rows))          # ECB never enters a Fed question


class CloseDayScript(unittest.TestCase):
    def test_runs_without_pythonpath(self):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "dac_close_day.py"), "--help"], cwd=tempfile.gettempdir(),
                           env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--root", r.stdout)


if __name__ == "__main__":
    unittest.main()
