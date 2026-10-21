import random
import unittest
from datetime import date, timedelta

from agent.studies import event_study as ES


def days(n, start=date(2015, 1, 1)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(1)
    return out


class T(unittest.TestCase):
    def setUp(self):
        rng = random.Random(1)
        self.D = days(1500)
        self.bench = [(d, rng.gauss(0.0003, 0.01)) for d in self.D]
        self.sec = {}
        for k in range(300):
            self.sec[k] = [(d, b + rng.gauss(0, 0.02)) for d, b in self.bench]
        self.events = [{"id": k, "security": k, "avail_date": self.D[rng.randrange(10, 1400)]} for k in range(300)]

    def test_entry_strictly_after_availability(self):
        e, w = ES.window(self.sec[0], self.D[100], 5)
        self.assertEqual(e, self.D[101])
        e, w = ES.window(self.sec[0], "2015-03-01", 5)   # a weekend: next trading day
        self.assertGreater(e, "2015-03-01")

    def test_null_is_insignificant_and_drift_detected(self):
        b = dict(self.bench)
        res = [ES.abnormal(ev, lambda s: self.sec[s], lambda s: self.bench, 20) for ev in self.events]
        self.assertLess(abs(ES.summarise(res)["t_date_clustered"]), 3)
        drift = {k: [(d, r + (0.002 if d > ev["avail_date"] else 0)) for d, r in self.sec[k]] for k, ev in enumerate(self.events)}
        res2 = [ES.abnormal(ev, lambda s: drift[s], lambda s: self.bench, 20) for ev in self.events]
        s = ES.summarise(res2)
        self.assertGreater(s["t_date_clustered"], 3)
        self.assertAlmostEqual(s["mean"], 0.04 + ES.summarise(res)["mean"], places=6)
        self.assertLess(ES.summarise(res2, cost=0.05)["mean"], 0)
        self.assertTrue(b)

    def test_short_window_dropped(self):
        ev = {"security": 0, "avail_date": self.D[-3]}
        self.assertIsNone(ES.abnormal(ev, lambda s: self.sec[s], lambda s: self.bench, 20))


if __name__ == "__main__":
    unittest.main()
