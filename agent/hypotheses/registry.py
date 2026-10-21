"""Hash-chained hypothesis registry: pre-registration, every trial counted, ONE locked-holdout touch per hypothesis.

Records: hypothesis (spec + digest + preregistered_at), trial (config, window='development', metrics), holdout_touch
(written BEFORE the holdout is computed; a second touch is refused), holdout_result, verdict."""
from pathlib import Path

from ..common import hashchain
from ..common.timeutil import iso_lisbon, iso_utc, now_utc


class RegistryError(Exception):
    pass


class HypothesisRegistry:
    def __init__(self, path: Path):
        self.path = Path(path)

    def entries(self):
        return hashchain.read_entries(self.path) if self.path.exists() else []

    def _append(self, rec):
        t = now_utc()
        rec.update(created_at_utc=iso_utc(t), created_at_lisbon=iso_lisbon(t))
        return hashchain.append(self.path, rec)

    def spec(self, hid):
        return next((e for e in self.entries() if e["record_type"] == "hypothesis" and e["hypothesis_id"] == hid), None)

    def register(self, spec) -> dict:
        prev = self.spec(spec.hypothesis_id)
        if prev:
            if prev["digest"] != spec.digest():
                raise RegistryError(f"{spec.hypothesis_id} already registered with a different spec: bump the id/version")
            return prev
        t = now_utc()
        return self._append({"record_type": "hypothesis", "hypothesis_id": spec.hypothesis_id, "family": spec.family,
                             "spec": spec.to_dict(), "digest": spec.digest(), "preregistered_at_utc": iso_utc(t),
                             "n_grid": len(spec.grid())})

    def record_trial(self, hid, config: dict, metrics: dict, code_version: str, window: str = "development") -> dict:
        if not self.spec(hid):
            raise RegistryError("register the hypothesis before any trial")
        if window != "development":
            raise RegistryError("trials are development-window only; the holdout goes through touch_holdout")
        if self.holdout_touched(hid):
            raise RegistryError("no development trials after the holdout touch (declare a new version)")
        n = sum(1 for e in self.entries() if e["record_type"] == "trial" and e["hypothesis_id"] == hid)
        return self._append({"record_type": "trial", "hypothesis_id": hid, "config": config, "window": window,
                             "metrics": metrics, "code_version": code_version, "trial_number": n + 1})

    def trials(self, hid=None, family=None):
        out = [e for e in self.entries() if e["record_type"] == "trial"]
        if hid:
            out = [e for e in out if e["hypothesis_id"] == hid]
        if family:
            fams = {e["hypothesis_id"]: e["family"] for e in self.entries() if e["record_type"] == "hypothesis"}
            out = [e for e in out if fams.get(e["hypothesis_id"]) == family]
        return out

    def holdout_touched(self, hid) -> bool:
        return any(e["record_type"] == "holdout_touch" and e["hypothesis_id"] == hid for e in self.entries())

    def touch_holdout(self, hid, reason: str, config: dict, window: list) -> dict:
        if not self.spec(hid):
            raise RegistryError("unknown hypothesis")
        if self.holdout_touched(hid):
            raise RegistryError(f"locked holdout already touched for {hid}: one evaluation per pre-registered hypothesis")
        return self._append({"record_type": "holdout_touch", "hypothesis_id": hid, "reason": reason, "config": config,
                             "window": window})

    def record_holdout_result(self, hid, metrics: dict, passed: bool, rule: str) -> dict:
        if not self.holdout_touched(hid):
            raise RegistryError("touch_holdout first")
        if any(e["record_type"] == "holdout_result" and e["hypothesis_id"] == hid for e in self.entries()):
            raise RegistryError("holdout result already recorded")
        return self._append({"record_type": "holdout_result", "hypothesis_id": hid, "metrics": metrics, "passed": passed,
                             "rule": rule})

    def record_verdict(self, hid, verdict: str, detail: dict) -> dict:
        return self._append({"record_type": "verdict", "hypothesis_id": hid, "verdict": verdict, "detail": detail})

    def counts(self) -> dict:
        es = self.entries()
        return {"hypotheses": sum(e["record_type"] == "hypothesis" for e in es),
                "trials": sum(e["record_type"] == "trial" for e in es),
                "holdout_touches": sum(e["record_type"] == "holdout_touch" for e in es)}

    def verify(self):
        return hashchain.verify(self.path)
