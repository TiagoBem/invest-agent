import tempfile
import unittest
from pathlib import Path

from agent.common import hashchain
from agent.studies import f2_prospective as P

FIT = {"beta": [0.0, 0.5, 0.1, 0.2], "q10": -0.1, "q90": 0.1}


def firm(last_end="2026-06-30", filed="2026-08-05", with_next=False):
    q = []
    ends = ["2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30"]
    starts = ["2024-10-01", "2025-01-01", "2025-04-01", "2025-07-01", "2025-10-01", "2026-01-01", "2026-04-01"]
    for i, (s, e) in enumerate(zip(starts, ends)):
        if e > last_end:
            break
        f = filed if e == last_end else e[:5] + str(int(e[5:7]) % 12 + 1).zfill(2) + "-10" if e[5:7] != "12" else str(int(e[:4]) + 1) + "-02-10"
        q.append([s, e, 1e8 * (1 + 0.02 * i), f, "10-Q"])
    if with_next:
        q.append(["2026-07-01", "2026-09-30", 1.2e8, "2026-10-28", "10-Q"])
    return {"cik": 1, "name": "X", "facts": {"Revenues": {"q": q, "a": []}}}


class T(unittest.TestCase):
    def test_select_unresolved_latest(self):
        s = P.select(firm(), "2026-10-21")
        self.assertIsNotNone(s)
        row, tgt = s
        self.assertEqual(row["end"], "2026-06-30")
        self.assertEqual(tgt[:7], "2026-09")
        self.assertIsNone(P.select(firm(), "2026-09-01"))          # target quarter not yet ended
        self.assertIsNone(P.select(firm(with_next=True), "2026-10-21"))  # already resolved

    def test_score_void_and_chain(self):
        row, tgt = P.select(firm(), "2026-10-21")
        fc = P.make_forecast(row, tgt, FIT, "X")
        later = {r["end"]: r for r in P.FQ.rows_for(P.FQ.QFirm(firm(with_next=True)), keep_unresolved=True)}
        s = P.score_one(fc, later, "2026-10-21")
        self.assertEqual(s["record_type"], "score")
        self.assertTrue(s["abs_err"]["OLS"] >= 0)
        v = P.score_one(fc, later, "2026-10-28")
        self.assertEqual(v["record_type"], "void")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            P.append_many(p, [{"record_type": "batch"}, fc, s])
            self.assertTrue(hashchain.verify(p).ok)
            ev = P.evaluate(hashchain.read_entries(p))
            self.assertEqual(ev["n_scored"], 1)


if __name__ == "__main__":
    unittest.main()
