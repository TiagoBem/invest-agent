"""D-152: key-day DAC debates — calendar, hold, gate, answer, never-rewrite, PIT inject."""
import json
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import tempfile
import unittest

from agent.agents.providers import HostSessionProvider, ProviderTimeout
from scripts.historical_sim import keyday as kd

CACHE = Path(__file__).resolve().parents[1] / "data-cache/historical_sim/agg"


def _cache(tmp: Path) -> Path:
    c = tmp / "agg"
    c.mkdir()
    (c / "fomc_calendar.json").write_text(json.dumps({"scheduled": [
        {"decision": "2015-12-16", "label": "December 15-16 Meeting - 2015"},
        {"decision": "2016-01-27", "label": "January 26-27 Meeting - 2016"}],
        "unscheduled": [{"decision": "2020-03-15", "label": "March 15 (unscheduled) Meeting - 2020"},
                        {"decision": "2020-03-19", "label": "March 19 (notation vote) - 2020"}]}))
    (c / "cpi_nsa.json").write_text(json.dumps([{"obs": "2015-10-01", "value": 1, "pub": "2015-12-01T00:00:00Z"}]))
    return c


def t_calendar_weekdays_tiers_and_selection(tmp_path):
    cal = kd.build_calendar(date(2015, 12, 1), date(2020, 12, 31), cache=_cache(tmp_path))
    days = {e["day"]: e for e in cal}
    assert all(date.fromisoformat(d).weekday() < 5 for d in days)
    assert days["2015-12-16"]["tier"] == 1 and "fomc_decision" in days["2015-12-16"]["kinds"]
    assert days["2020-03-16"]["tier"] == 1  # Sunday 15 Mar unscheduled cut maps to Monday
    assert "2020-03-19" not in days or "fomc_unscheduled" not in days["2020-03-19"]["kinds"]  # notation votes ignored
    assert days["2016-01-27"]["tier"] == 2 and days["2015-12-01"]["kinds"] == ["cpi_visible"]
    sel = kd.select(cal, "2015-12-16", 5)
    assert len(sel) == 5 and all(e["day"] > "2015-12-16" for e in sel)
    assert [e["day"] for e in sel] == sorted(e["day"] for e in sel)


def t_real_calendar_counts():
    if not (CACHE / "fomc_calendar.json").exists():
        return
    cal = kd.build_calendar(date(2014, 9, 27))
    k = kd._by_kind(cal)
    assert k["fomc_decision"] >= 90 and k["anchor"] == len(kd.ANCHORS)


def t_provider_hold_extends_wait(tmp_path):
    prov = HostSessionProvider(tmp_path, wait_seconds=0.2, poll=0.05, hold_max_seconds=5)
    req = {"role": "r", "packet": {"day": "2016-06-24"}}
    from agent.agents.providers import request_id
    rid = request_id(req)
    (tmp_path / "requests").mkdir(exist_ok=True)
    (tmp_path / "requests" / f"{rid}.hold").write_text("{}")

    def respond():
        time.sleep(0.6)
        (tmp_path / "responses" / f"{rid}.json").write_text(json.dumps({"output": {"ok": 1}}))
    threading.Thread(target=respond).start()
    assert prov.complete(req)["output"] == {"ok": 1}


def t_provider_without_hold_times_out(tmp_path):
    prov = HostSessionProvider(tmp_path, wait_seconds=0.2, poll=0.05, hold_max_seconds=5)
    with _raises(ProviderTimeout):
        prov.complete({"role": "r", "packet": {"day": "2016-06-27"}})
    prov0 = HostSessionProvider(tmp_path, wait_seconds=0.2, poll=0.05)  # default: hold ignored
    from agent.agents.providers import request_id
    req = {"role": "r", "packet": {"day": "2016-06-28"}}
    (tmp_path / "requests" / f"{request_id(req)}.hold").write_text("{}")
    with _raises(ProviderTimeout):
        prov0.complete(req)


def _lived(tmp: Path, day="2016-06-24", last="2016-06-23", sel_day="2016-06-24") -> tuple[Path, str]:
    lv = tmp / "lived"
    q = lv / "host_queue"
    (q / "requests").mkdir(parents=True)
    (q / "responses").mkdir()
    (lv / "state.json").write_text(json.dumps({"last_day": last, "agg": {}}))
    pk = {"day": day, "as_of": f"{day}T21:00:00Z", "evidence_ids": ["ctx:curve:1"],
          "backtest_so_far": {"id": "bt:cumulative", "through": last, "actual": {"n": 1, "brier": 0.25, "pnl_sum": 0},
                              "vs_actual": {}}}
    draft = {"targets": {"ust10y": {"m0_before": 0.45, "m0_after": 0.45, "weight": 0.0,
                                     "roles": {"BASE": {"p": 0.45}, "QNT": {"p": 0.6}}}}}
    rid = "abc123"
    (q / "requests" / f"{rid}.json").write_text(json.dumps({"request_id": rid, "packet": pk, "rule_draft": draft,
                                                            "prompt": "P", "prompt_version": "dac-m0-daily-2"}))
    kd.kd_dir(lv)
    (lv / "keyday" / "selected.json").write_text(json.dumps({"days": {sel_day: {"day": sel_day, "labels": ["Brexit"],
                                                                         "kinds": ["anchor"], "tier": 1}}}))
    return lv, rid


def _commit_r0(lv: Path, rid: str):
    d = lv / "keyday/answers" / rid
    d.mkdir(parents=True, exist_ok=True)
    for role, p in (("QNT", 0.41), ("MAC", 0.43)):
        (d / f"{role}.r0.json").write_text(json.dumps({"role": role, "round": 0, "targets": {"ust10y": {"p": p, "why": "w"}}}))
    return kd.reveal(rid, lv)


ANS = {"targets": {"ust10y": {"m0_after": 0.42, "weight": 0.0, "roles": {"QNT": {"p": 0.42, "why": "x"},
                                                                           "MAC": {"p": 0.4, "why": "y"}},
                              "adv_attack": "a", "evidence": ["ctx:curve:1"]}},
       "roles": {"QNT": {"p": 0.42, "why": "x"}, "MAC": {"p": 0.4, "why": "y"},
                 "ADV": {"fresh_context": True, "objection": "o", "lenses": {
                     n: {"material": False, "note": "n"} for n in ("correct", "current", "source_real")}},
                 "JUI": {"scoreable": True}, "RSK": {"veto": False}, "EXE": {"chooses_size": False}},
       "lesson": "flight to quality"}


def t_gate_holds_writes_request_and_answer_decides(tmp_path):
    lv, rid = _lived(tmp_path)
    assert kd.gate(rid, lv) == kd.HELD
    assert (lv / "host_queue/requests" / f"{rid}.hold").exists()
    md = list((lv / "keyday/requests").glob("*.md"))
    js = json.loads(next((lv / "keyday/requests").glob("*.json")).read_text())
    assert md and js["packet"]["backtest_so_far"]["id"] == "bt:cumulative" and "scripted_host_shadow" not in js
    assert kd.gate(rid, lv) == kd.HELD  # still within timeout
    f = tmp_path / "a.json"
    f.write_text(json.dumps(ANS))
    with _raises(SystemExit):  # D-154: blind round 0 must be revealed first
        kd.answer(rid, str(f), lv)
    _commit_r0(lv, rid)
    assert kd.answer(rid, str(f), lv).startswith("OK")
    r = json.loads((lv / "host_queue/responses" / f"{rid}.json").read_text())
    assert r["provenance"]["provider"] == "dac-bots-keyday-debate" and "roles" in r["output"]
    assert not (lv / "host_queue/requests" / f"{rid}.hold").exists()
    with _raises(SystemExit):  # second answer refused
        kd.answer(rid, str(f), lv)


def t_gate_timeout_releases_to_scripted_and_answer_refused(tmp_path):
    lv, rid = _lived(tmp_path)
    assert kd.gate(rid, lv) == kd.HELD
    later = datetime.now(timezone.utc) + timedelta(hours=10)
    assert kd.gate(rid, lv, now=later) == kd.RELEASE
    assert not (lv / "host_queue/requests" / f"{rid}.hold").exists()
    f = tmp_path / "a.json"
    f.write_text(json.dumps(ANS))
    with _raises(SystemExit):
        kd.answer(rid, str(f), lv)


def t_never_rewrite_and_non_key_days(tmp_path):
    lv, rid = _lived(tmp_path, day="2016-06-24", last="2016-06-24")
    assert kd.gate(rid, lv) == kd.RELEASE  # already checkpointed
    lv2, rid2 = _lived(tmp_path / "b", day="2016-06-27", last="2016-06-24")
    assert kd.gate(rid2, lv2) == kd.RELEASE  # not a key day


def t_budget_cap(tmp_path):
    lv, rid = _lived(tmp_path)
    (lv / "keyday/config.json").write_text(json.dumps({"max_debates": 0}))
    assert kd.gate(rid, lv) == kd.RELEASE


def t_inject_is_pit(tmp_path):
    lv, rid = _lived(tmp_path)
    assert kd.gate(rid, lv) == kd.HELD
    f = tmp_path / "a.json"
    f.write_text(json.dumps(ANS))
    _commit_r0(lv, rid)
    kd.answer(rid, str(f), lv)
    settled = {"record_type": "day", "day": "2016-06-27", "settled": [
        {"made_day": "2016-06-24", "series": "ust10y", "status": "scored", "up": False, "brier_post": 0.1764,
         "brier_pre": 0.2025, "pnl_frac": 0.0}]}
    (lv / "lessons.jsonl").write_text(json.dumps(settled) + "\n")
    assert "No key-day outcome scored yet." in kd.inject_text(lv)  # last_day 2016-06-23 < settle day
    (lv / "state.json").write_text(json.dumps({"last_day": "2016-06-27", "agg": {}}))
    t = kd.inject_text(lv)
    assert "n=1" in t and "p_debate=0.42" in t and "Lesson 2016-06-24" in t
    assert "Brexit" not in t and "selected key day" in t  # D-154: hindsight label never reaches the bots


class _raises:
    def __init__(self, exc):
        self.exc = exc

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if et is None or not issubclass(et, self.exc):
            raise AssertionError(f"{self.exc} not raised")
        return True


class KeyDayD152(unittest.TestCase):
    pass


def _bind(fn):
    def m(self):
        if fn.__code__.co_argcount:
            with tempfile.TemporaryDirectory() as d:
                fn(Path(d))
        else:
            fn()
    return m


for _n, _f in list(globals().items()):
    if _n.startswith("t_") and callable(_f):
        setattr(KeyDayD152, "test_" + _n[2:], _bind(_f))
