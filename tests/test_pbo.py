import random
import unittest

from agent.hypotheses import pbo


def noise(T, N, seed, edge=None):
    rng = random.Random(seed)
    return [[rng.gauss((edge or {}).get(n, 0.0), 1.0) for n in range(N)] for _ in range(T)]


class T(unittest.TestCase):
    def test_pure_noise_is_overfit_about_half(self):
        r = pbo.cscv(noise(480, 20, 1), S=10)
        self.assertEqual(r["n_splits"], 252)
        self.assertGreater(r["pbo"], 0.3)
        self.assertLess(r["pbo"], 0.8)

    def test_true_edge_low_pbo(self):
        r = pbo.cscv(noise(480, 20, 2, edge={3: 0.4}), S=10)
        self.assertLess(r["pbo"], 0.05)
        self.assertEqual(r["prob_oos_loss"], 0.0)

    def test_identical_configs_tie_at_median(self):
        rng = random.Random(3)
        col = [rng.gauss(0, 1) for _ in range(100)]
        r = pbo.cscv([[c, c] for c in col], S=4)
        self.assertEqual(r["pbo"], 1.0)   # ties -> rank = median -> logit 0 counts as overfit (conservative)

    def test_validation(self):
        with self.assertRaises(ValueError):
            pbo.cscv(noise(100, 3, 4), S=5)
        with self.assertRaises(ValueError):
            pbo.cscv(noise(100, 1, 4), S=4)
        r = pbo.cscv(noise(103, 3, 4), S=4)
        self.assertEqual(r["T_dropped"], 3)


if __name__ == "__main__":
    unittest.main()
