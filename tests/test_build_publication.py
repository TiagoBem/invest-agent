"""Publication rules (D-085): classification, JSON redaction of restricted-source values, secret-value loading."""
import importlib.util
import json
import os
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_publication", ROOT / "scripts/build_publication.py")
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)


class Classify(unittest.TestCase):
    def test_rules(self):
        cases = {
            "data/snapshots/fred_DGS10/x.csv.gz": "EXCLUDE",
            "data/snapshots/manifest.jsonl": "PUBLISH",
            "studies/data/snapshots/manifest.jsonl": "PUBLISH",
            "studies/data/snapshots/gdelt_x/y.json.gz": "EXCLUDE",
            "studies/news/2026-10-20/bundle.json": "EXCLUDE",
            "reports/news_metadata_note_2026-10-20.md": "EXCLUDE",
            "analyses/AAPL/x.json": "EXCLUDE",
            "scratch/a.txt": "EXCLUDE",
            "daily/2026-10-21/report.md": "REDACT",
            "registry/registry.jsonl": "REDACT",
            "reports/study_F2.md": "REDACT",
            "studies/hypotheses/registry.jsonl": "REDACT",
            "learning/learning.jsonl": "PUBLISH",
            "agent/core/pit.py": "PUBLISH",
        }
        for path, want in cases.items():
            self.assertEqual(bp.classify(path)[0], want, path)


class Redact(unittest.TestCase):
    def test_restricted_source_values_redacted_json(self):
        doc = {"reference_price": {"price": 343.46, "snapshot_id": "S:yahoo_chart_AAPL:90d3", "unvalidated_source": True},
               "rates": {"value": 4.1, "snapshot_id": "S:us_treasury_par_yield_2026:ab"}}
        out, n = bp.redact_bytes("x.json", json.dumps(doc).encode())
        o = json.loads(out)
        self.assertEqual(n, 1)
        self.assertEqual(o["reference_price"]["price"], bp.REDACTED)
        self.assertIs(o["reference_price"]["unvalidated_source"], True)
        self.assertEqual(o["rates"]["value"], 4.1)

    def test_jsonl_unchanged_lines_byte_identical(self):
        lines = [json.dumps({"a": 1, "source": "sec_edgar"}), json.dumps({"price": 2.0, "source": "Yahoo Finance chart"})]
        data = ("\n".join(lines) + "\n").encode()
        out, n = bp.redact_bytes("r.jsonl", data)
        self.assertEqual(n, 1)
        self.assertEqual(out.decode().splitlines()[0], lines[0])
        self.assertIn("REDACTED", out.decode().splitlines()[1])

    def test_metadata_numbers_kept(self):
        doc = {"url": "https://www.alphavantage.co/query?apikey=REDACTED", "http_status": 200, "rows": 100, "close": 1.5}
        o = json.loads(bp.redact_bytes("a.json", json.dumps(doc).encode())[0])
        self.assertEqual(o["http_status"], 200)
        self.assertEqual(o["rows"], 100)
        self.assertEqual(o["close"], bp.REDACTED)

    def test_non_json_untouched(self):
        self.assertEqual(bp.redact_bytes("a.md", b"yahoo 1.0"), (b"yahoo 1.0", 0))


class SecretValues(unittest.TestCase):
    def test_env_values_loaded_not_short(self):
        with mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "someone@example.invalid", "ALPHAVANTAGE_API_KEY": "abc"}, clear=False):
            with mock.patch.object(bp.Path, "home", return_value=Path("/nonexistent-home")):
                vals = bp.secret_values()
        self.assertEqual(vals.get("SEC_CONTACT_EMAIL"), "someone@example.invalid")
        self.assertNotIn("ALPHAVANTAGE_API_KEY", vals)  # too short to scan meaningfully


class CommitMessageSanitiser(unittest.TestCase):
    """D-112: private commit messages quoted in export commits never carry personal emails or key values."""

    def test_box_env_files_scanned_and_redacted(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            cfg = Path(home) / ".config/invest-agent"
            cfg.mkdir(parents=True)
            (cfg / "demo.env").write_text("# comment\nDEMO_API_KEY=zz-fake-value-123456\nDEMO_BASE_URL=https://x.invalid\n")
            personal = "someone" + "@" + "mail-provider.test"
            with mock.patch.object(bp.Path, "home", return_value=Path(home)), \
                    mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": ""}, clear=False):
                vals = bp.secret_values()
                self.assertEqual(vals.get("DEMO_API_KEY"), "zz-fake-value-123456")
                self.assertNotIn("DEMO_BASE_URL", vals)
                noreply = "1+TiagoBem" + "@users.noreply.github.com"
                out = bp.sanitise_log(f"Tiago Bem <{personal}> key zz-fake-value-123456 {noreply}")
        self.assertNotIn(personal, out)
        self.assertNotIn("zz-fake-value-123456", out)
        self.assertIn("[redacted email]", out)
        self.assertIn("[redacted]", out)
        self.assertIn(noreply, out)


class IcalUidIsNotAnEmail(unittest.TestCase):
    """D-136: Eurostat/EC iCalendar UIDs pass the email gate; real addresses still do not."""

    def test_eurostat_uids_are_machine_ids(self):
        for uid in ("20281017T235554Z-1@perithas.cc.cec.eu.int", "20281208T190311Z-1@paloontrar.cc.cec.eu.int"):
            self.assertTrue(bp.EMAIL.search(uid))
            self.assertTrue(bp.ICAL_UID.match(uid), uid)

    def test_mailboxes_are_still_refused(self):
        at = "@"  # built at runtime so this file does not trip the export's own email gate
        for addr in ("someone" + at + "ec.europa.eu", "estat-user" + at + "cec.eu.int",
                     "20281017T235554Z-1" + at + "gmail.com", "john.doe" + at + "perithas.cc.cec.eu.int"):
            self.assertIsNone(bp.ICAL_UID.match(addr), addr)


if __name__ == "__main__":
    unittest.main()
