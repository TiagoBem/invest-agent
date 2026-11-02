"""Opportunities note: deterministic build from fixtures; refuses recommendation language; states gaps."""
import json
import tempfile
import unittest
from pathlib import Path

from agent.common.fetch import FetchResult
from agent.studies import macro_data as M, opportunities as O
from agent.snapshots import SnapshotStore
from tests.test_macro_adapters import BIS_CSV, jsonstat

TREAS = ("Date,1 Mo,3 Mo,2 Yr,10 Yr,30 Yr\n" + "\n".join(
    f"10/{d:02d}/2026,4.30,4.20,4.70,5.10,5.40" for d in range(1, 31) if d % 7 not in (3, 4)) + "\n").encode()


def ecb_xml(days):
    cubes = "".join(f'<Cube time="2026-10-{d:02d}"><Cube currency="USD" rate="{1.10 + d / 1000:.4f}"/>'
                    f'<Cube currency="GBP" rate="0.85"/></Cube>' for d in days)
    return (f'<?xml version="1.0"?><gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" '
            f'xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"><Cube>{cubes}</Cube></gesmes:Envelope>').encode()


class Opportunities(unittest.TestCase):
    def test_build_and_render(self):
        days = [d for d in range(1, 31) if d % 7 not in (3, 4)]

        def fake(url, headers=None, **kw):
            b = BIS_CSV if "bis.org" in url else TREAS if "treasury" in url else ecb_xml(days) if "ecb" in url else jsonstat([2.0, 2.1, 2.2])
            return FetchResult(url, "ok", 200, b, None, 1, 1)
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            M.fetch(base, fetcher=fake)
            st = SnapshotStore(base)
            st.fetch_and_store("us_treasury_par_yield:2026", "https://treasury.example.invalid", "csv", fetcher=fake)
            st.fetch_and_store("ecb_eurofxref:hist90d", "https://ecb.example.invalid", "xml", fetcher=fake)
            # The BIS adapter bounds publication by the snapshot's retrieval time (no release calendar), and the
            # fixture snapshot is retrieved "now"; a fixed 31 Oct cutoff made this test fail from 1 Nov 2026 on
            # (same clock-dependence class as 120618b). Cutoff = the later of 31 Oct 12:00 UTC and now + 1h.
            from datetime import datetime, timedelta, timezone
            cutoff = max(datetime(2026, 10, 31, 12, tzinfo=timezone.utc),
                         datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
            r = O.build(base, cutoff=cutoff)
            self.assertEqual(r["rates"]["date"], "2026-10-30")
            self.assertAlmostEqual(r["derived"]["ea_expost_real_policy_rate"]["value"], 2.5 - 2.2)
            u = r["fx"]["usd_bill_for_eur_investor"]
            self.assertEqual(u["status"], "ok")
            self.assertAlmostEqual((1 + u["local_return"]) * (1 + u["fx_return"]) - 1, u["base_return"], places=10)
            md = O.render(r)
            for s in ("What can be evaluated", "What is missing", "Conclusions that are possible", "not advice"):
                self.assertIn(s, md)
            self.assertIn("unavailable (no daily bundle given)", md)

    def test_recommendation_language_refused(self):
        d = {"cutoff_lisbon": "2026-10-20T21:00:00+01:00", "inputs": {}, "rates": None, "fx": None, "macro": {},
             "macro_errors": ["we recommend you buy X"], "screen": None, "derived": {}}
        with self.assertRaises(ValueError):
            O.render(d)
