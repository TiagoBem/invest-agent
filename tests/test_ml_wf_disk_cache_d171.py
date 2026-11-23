"""D-171: the walk-forward prefix cache persists across runner restarts without changing forecasts."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

from agent.evaluation import ml_channels as ML
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_ml_channels_d149 import Signal, day  # noqa: E402


def series(n=140, horizon=20):
    return [{"made": day(i), "settle": day(i + horizon), "x": [i % 2], "y": i % 2} for i in range(n)]


class WfDiskCache(unittest.TestCase):
    def setUp(self):
        ML._WF_CACHE.clear()
        self._disk = dict(ML._WF_DISK)
        self.path = Path(tempfile.mkdtemp()) / "ml_wf_cache" / "hist_sim.pkl"

    def tearDown(self):
        ML._WF_CACHE.clear()
        ML._WF_DISK.clear()
        ML._WF_DISK.update(self._disk)

    def _restart(self):
        ML._WF_CACHE.clear()
        ML._WF_DISK.update(path=None, loaded=False, dirty=0)

    def test_restart_resumes_from_disk_and_matches_fresh(self):
        rows = series()
        kw = dict(fold_size=20, min_train=20, min_cal=20)
        ML._cached_walk_forward("k", rows[:100], Signal(), **kw)
        ML._WF_DISK["path"] = self.path
        self.assertTrue(ML.wf_disk_save(force=True))
        self._restart()
        self.assertEqual(ML.wf_disk_load(self.path), 1)
        self.assertEqual(ML.wf_disk_load(self.path), 0)  # once per process
        resumed = ML._cached_walk_forward("k", rows, Signal(), **kw)
        fresh = ML.walk_forward(rows, Signal(), **kw)
        self.assertEqual([r["p"] for r in resumed], [r["p"] for r in fresh])
        self.assertEqual([r["y"] for r in resumed], [r["y"] for r in fresh])

    def test_fingerprint_mismatch_is_ignored(self):
        ML._cached_walk_forward("k", series(60), Signal(), fold_size=20, min_train=20, min_cal=20)
        ML._WF_DISK["path"] = self.path
        ML.wf_disk_save(force=True)
        self._restart()
        orig = ML.VERSION
        try:
            ML.VERSION = "mq-ml-other"
            self.assertEqual(ML.wf_disk_load(self.path), 0)
            self.assertEqual(ML._WF_CACHE, {})
        finally:
            ML.VERSION = orig

    def test_corrupt_or_missing_file_never_raises(self):
        self.assertEqual(ML.wf_disk_load(self.path), 0)
        self._restart()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(b"not a pickle")
        self.assertEqual(ML.wf_disk_load(self.path), 0)

    def test_save_is_throttled(self):
        ML._cached_walk_forward("k", series(60), Signal(), fold_size=20, min_train=20, min_cal=20)
        ML._WF_DISK.update(path=self.path, dirty=1)
        self.assertFalse(ML.wf_disk_save())
        ML._WF_DISK["dirty"] = ML._WF_DISK["save_every"]
        self.assertTrue(ML.wf_disk_save())
        self.assertTrue(self.path.exists())


if __name__ == "__main__":
    unittest.main()
