import unittest

from agent.hypotheses import engine_v2 as E2, strategies as S
from agent.studies import bls_nowcast as N


class _P(dict):
    pass


class BatchB2Tests(unittest.TestCase):
    def _panel(self, n=40):
        ms = [f"{2000 + i // 12}-{i % 12 + 1:02d}" for i in range(n)]
        p = {"months": ms, "decision_time": [f"{m}-27T13:15:00Z" for m in ms],
             "macro": {"LNS14000000": [5.0] * n, "CUUR0000SA0": [100 + i for i in range(n)]},
             "avail_macro": {k: [f"{ms[min(i + 2, n - 1)]}-01T00:00:00Z" if i + 2 < n else "9999-01-01T00:00:00Z" for i in range(n)]
                             for k in ("LNS14000000", "CUUR0000SA0")}}
        return p

    def test_macro_lookahead_refused(self):
        p = self._panel()
        v = E2.AuditedView(p, 30)
        self.assertEqual(v.macro("LNS14000000", 27), 5.0)          # month i-3: available on the 1st of i-1
        with self.assertRaises(E2.LookAhead):
            v.macro("LNS14000000", 28)                               # month i-2: available on the 1st of i > decision

    def test_dm_and_ols(self):
        b = N._ols([[1.0, x] for x in range(10)], [2 + 3 * x for x in range(10)])
        self.assertAlmostEqual(b[0], 2, places=6); self.assertAlmostEqual(b[1], 3, places=6)
        t, p = N.dm_test([0.1] * 50, [1.0 + 0.01 * (i % 3) for i in range(50)])
        self.assertLess(p, 0.01)

    def test_regime_filter_cash_on_missing(self):
        p = self._panel()
        p["macro"]["LNS14000000"][20] = None
        v = E2.AuditedView(p, 30)
        self.assertEqual(S.fx_carry_regime(v, {"filter": "sahm_ok"}), {})


if __name__ == "__main__":
    unittest.main()
