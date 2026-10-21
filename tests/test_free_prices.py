"""D-095 free price path: IEX TOPS parser, SEC FTD parser, split logic, PIT symbol map. Offline, synthetic data."""
import gzip, io, json, shutil, struct, subprocess, tempfile, unittest, zipfile
from pathlib import Path

from agent.prices import equity_panel as EP, iex_hist, sec_ftd


def _trade(ts, sym, size, px, flags=0):
    body = struct.pack("<BBq8sIqq", 0x54, flags, ts, sym.ljust(8).encode(), size, int(round(px * 10000)), 1)
    return struct.pack("<H", len(body)) + body


def _frame(msgs):
    payload = b"".join(msgs)
    tp = struct.pack("<BBHIIHHqqq", 1, 0, 0x8003, 1, 1, len(payload), len(msgs), 0, 0, 0)
    udp_payload = tp + payload
    eth = b"\x00" * 12 + b"\x08\x00"
    ip = bytes([0x45, 0]) + struct.pack(">H", 20 + 8 + len(udp_payload)) + b"\x00" * 5 + bytes([17]) + b"\x00" * 10
    udp = struct.pack(">HHHH", 1, 2, 8 + len(udp_payload), 0)
    return eth + ip + udp + udp_payload


@unittest.skipUnless(shutil.which("gcc"), "gcc needed")
class TestIexParser(unittest.TestCase):
    def test_regular_session_bar(self):
        t0, t1 = 1_000_000_000, 2_000_000_000
        msgs = [_trade(t0 - 1, "AAA", 100, 9.0),                 # pre-open: excluded
                _trade(t0 + 10, "AAA", 100, 10.0), _trade(t0 + 20, "AAA", 50, 11.0),
                _trade(t0 + 30, "AAA", 10, 50.0, flags=0x40),    # odd lot: excluded
                _trade(t0 + 40, "AAA", 100, 10.5), _trade(t1 + 5, "AAA", 100, 12.0),  # after close: excluded
                _trade(t0 + 50, "BBB", 200, 20.0, flags=0x20)]   # extended hours flag: excluded
        frame = _frame(msgs)
        pcap = struct.pack("<IHHiIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1) + struct.pack("<IIII", 0, 0, len(frame), len(frame)) + frame
        out = subprocess.run([str(iex_hist._binary()), str(t0), str(t1)], input=pcap, capture_output=True, check=True).stdout.decode()
        rows = [l.split(",") for l in out.strip().splitlines()]
        self.assertEqual(rows[0][:5], ["symbol", "open", "high", "low", "close"])
        aaa = [r for r in rows if r[0] == "AAA"][0]
        self.assertEqual([float(x) for x in aaa[1:5]], [10.0, 11.0, 10.0, 10.5])
        self.assertEqual(float(aaa[6]), 250)
        self.assertFalse([r for r in rows if r[0] == "BBB"])

    def test_session_bounds_dst(self):
        o, c = iex_hist.session_bounds_ns("2018-06-29")
        self.assertEqual((o, c), (1530279000000000000, 1530302400000000000))
        o, c = iex_hist.session_bounds_ns("2018-12-31")      # EST: 14:30 UTC open
        self.assertEqual(o % 86_400_000_000_000, 14 * 3600 * 10**9 + 30 * 60 * 10**9)

    def test_largest_tops_file_wins(self):
        idx = {"20171130": [{"feed": "TOPS", "size": "243", "link": "a"}, {"feed": "TOPS", "size": "687900159", "link": "b"},
                            {"feed": "DEEP", "size": "9", "link": "c"}]}
        self.assertEqual(iex_hist.tops_entry("2017-11-30", idx)["link"], "b")

    def test_weekend_stubs_excluded(self):
        idx = {"20180929": [{"feed": "TOPS", "size": "243"}], "20180928": [{"feed": "TOPS", "size": "600000000"}]}
        self.assertEqual(iex_hist.available_days(idx), ["2018-09-28"])


class TestFtd(unittest.TestCase):
    def test_parse(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "cnsfails201807a.zip"
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("cnsfails201807a.txt", "SETTLEMENT DATE|CUSIP|SYMBOL|QUANTITY (FAILS)|DESCRIPTION|PRICE\n"
                           "20180702|037833100|AAPL|1000|APPLE INC|185.11\n20180702|X|ZZZ|5|NO PRICE|.\n")
            rs = list(sec_ftd.rows(p))
            self.assertEqual(rs[0]["settle"], "2018-07-02"); self.assertEqual(rs[0]["prev_close"], 185.11)
            self.assertIsNone(rs[1]["prev_close"])
            got = sec_ftd.closes_for_months({"2018-06"}, cache=Path(d))
            self.assertEqual(got["2018-07-02"]["AAPL"], 185.11)


class TestSplits(unittest.TestCase):
    def test_split_like(self):
        self.assertEqual(EP._split_like(4.02), 4)
        self.assertEqual(EP._split_like(0.1), 0.1)
        self.assertIsNone(EP._split_like(3.5))

    def test_monthly_returns_split_adjusted_and_genuine_jump_kept(self):
        class SM:
            def cik(self, s, d):
                return {"AAA": "1", "BBB": "2"}.get(s)
        class SH:
            def asof(self, c, d):
                return {"1": 100.0, "2": 100.0}[c] if d < "2020-02" else {"1": 400.0, "2": 100.0}[c]
            def first_after(self, c, d, within_days=150):
                return self.asof(c, "2020-03")
        days = ["2020-01-31", "2020-02-28"]
        prices = {days[0]: {"AAA": {"close": 100.0}, "BBB": {"close": 10.0}}, days[1]: {"AAA": {"close": 26.0}, "BBB": {"close": 3.6}}}
        st = {}
        from collections import defaultdict
        st = defaultdict(int)
        r = EP.monthly_returns(days, prices, SM(), SH(), st)
        self.assertAlmostEqual(r["1"][days[1]], 0.04)          # 4:1 split confirmed by SEC shares
        self.assertAlmostEqual(r["2"][days[1]], -0.64)         # -64 %: not a split ratio, kept as genuine
        self.assertEqual(st["split_adjusted"], 1)


if __name__ == "__main__":
    unittest.main()
