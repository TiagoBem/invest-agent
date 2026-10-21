"""Versioned, append-only, hash-chained registry of analyses and forecasts
(registry/registry.jsonl). Tamper-evident, not immutable.

Versioning: records belong to a family_id. A revision is a NEW record with
version = previous + 1 and supersedes = previous record_id. Nothing is ever
edited in place. Null fields that the schema treats as "justified only if
evidence exists" must carry a *_null_reason.
"""
import subprocess
from pathlib import Path

from . import METHODOLOGY_VERSION
from .common import hashchain
from .common.timeutil import iso_lisbon, iso_utc, now_utc


class RegistryError(Exception):
    pass


FORECAST_REQUIRED = ["asset", "reference_price", "horizon", "evaluation_date", "question",
                     "expected_outcome", "probability", "price_interval", "assumptions", "sources",
                     "methodology_version", "code_git_commit", "data_snapshot_hashes", "supersedes"]
NULLABLE_WITH_REASON = ["expected_outcome", "probability", "price_interval"]

# forecast/2 (2026-10-19): adds the evaluation-design fields. forecast/1 records stay valid as written.
FORECAST_V2_EXTRA = ["forecast_schema", "asset_class", "instrument_id", "information_cutoff", "baseline", "benchmark",
                     "outcome_definition", "scoring_method", "model_version", "prompt_version", "strategy_version",
                     "code_version"]
SCORING_METHODS = ("brier", "log_loss", "interval_coverage", "directional_accuracy", "pinball", "crps", "not_scorable")
NULL_OK_VERSIONS = ("model_version", "prompt_version", "strategy_version")   # null means "not used", needs reason


def git_state(repo: Path) -> dict:
    def run(*a):
        r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, timeout=15)
        return r.stdout.strip() if r.returncode == 0 else None
    head = run("rev-parse", "HEAD")
    dirty = run("status", "--porcelain", "--", "agent", "config")
    return {"code_git_commit": head, "code_dirty": bool(dirty) if dirty is not None else None}


class Registry:
    def __init__(self, path: Path):
        self.path = Path(path)

    def entries(self):
        return hashchain.read_entries(self.path)

    def verify(self):
        return hashchain.verify(self.path)

    def family(self, family_id: str):
        return [e for e in self.entries() if e.get("family_id") == family_id]

    def latest(self, family_id: str):
        fam = self.family(family_id)
        return max(fam, key=lambda e: e["version"]) if fam else None

    def next_record_id(self, family_id: str) -> str:
        prev = self.latest(family_id)
        return f"{family_id}:v{1 if prev is None else prev['version'] + 1}"

    def _register(self, record_type: str, family_id: str, body: dict, supersedes: str | None) -> dict:
        prev = self.latest(family_id)
        if prev is None and supersedes is not None:
            raise RegistryError("supersedes given but family has no previous record")
        if prev is not None and supersedes != prev["record_id"]:
            raise RegistryError(f"family {family_id} exists; a revision must supersede {prev['record_id']}")
        t = now_utc()
        version = 1 if prev is None else prev["version"] + 1
        rec = {"record_type": record_type, "family_id": family_id, "version": version,
               "record_id": f"{family_id}:v{version}",
               "supersedes": supersedes,
               "created_at_utc": iso_utc(t), "created_at_lisbon": iso_lisbon(t),
               "methodology_version": body.pop("methodology_version", METHODOLOGY_VERSION)}
        rec.update(body)
        return hashchain.append(self.path, rec)

    def register_analysis(self, family_id: str, body: dict, supersedes: str | None = None) -> dict:
        for k in ("asset", "report_path", "report_sha256", "data_snapshot_hashes", "code_git_commit"):
            if k not in body:
                raise RegistryError(f"analysis missing {k}")
        return self._register("analysis", family_id, dict(body), supersedes)

    def register_forecast(self, family_id: str, body: dict, supersedes: str | None = None) -> dict:
        body = dict(body)
        body.setdefault("supersedes", supersedes)
        missing = [k for k in FORECAST_REQUIRED if k not in body]
        if missing:
            raise RegistryError(f"forecast missing fields {missing}")
        for k in NULLABLE_WITH_REASON:
            if body[k] is None and not body.get(f"{k}_null_reason"):
                raise RegistryError(f"{k} is null without {k}_null_reason")
        if body["probability"] is not None and not (0.0 <= body["probability"] <= 1.0):
            raise RegistryError("probability must be within [0,1]")
        if body.get("forecast_schema") == "forecast/2":
            self._check_v2(body)
        body.pop("supersedes")
        return self._register("forecast", family_id, body, supersedes)

    @staticmethod
    def _check_v2(body):
        from datetime import datetime, timezone
        missing = [k for k in FORECAST_V2_EXTRA if k not in body]
        if missing:
            raise RegistryError(f"forecast/2 missing fields {missing}")
        cut = datetime.fromisoformat(body["information_cutoff"])
        if cut.tzinfo is None:
            raise RegistryError("information_cutoff must carry a timezone")
        if cut > datetime.now(timezone.utc):
            raise RegistryError("information_cutoff in the future")
        if body["evaluation_date"] <= body["information_cutoff"][:10]:
            raise RegistryError("evaluation_date must be after information_cutoff")
        for s_ in body.get("data_snapshot_hashes", []):
            r = s_.get("retrieved_at_utc")
            if r and datetime.fromisoformat(r.replace("Z", "+00:00")) > cut:
                raise RegistryError(f"input {s_.get('snapshot_id')} retrieved after information_cutoff (leakage)")
        if body["scoring_method"] not in SCORING_METHODS:
            raise RegistryError(f"scoring_method must be one of {SCORING_METHODS}")
        if body["scoring_method"] == "not_scorable" and not body.get("scoring_method_null_reason"):
            raise RegistryError("not_scorable requires scoring_method_null_reason")
        if body["scoring_method"] in ("brier", "log_loss") and body["probability"] is None:
            raise RegistryError(f"{body['scoring_method']} needs a probability")
        if body["scoring_method"] == "interval_coverage" and body["price_interval"] is None:
            raise RegistryError("interval_coverage needs a price_interval")
        if body["scoring_method"] == "pinball" and not body.get("quantiles"):
            raise RegistryError("pinball needs quantiles {tau: value}")
        if body["scoring_method"] == "crps" and not (body.get("ensemble") or body.get("normal")):
            raise RegistryError("crps needs an ensemble or normal {mu, sigma}")
        if body["scoring_method"] == "directional_accuracy" and body.get("direction") not in (-1, 1):
            raise RegistryError("directional_accuracy needs direction +1/-1")
        for k in ("baseline", "benchmark", "outcome_definition"):
            if not body[k]:
                raise RegistryError(f"{k} must be defined before the outcome is known")
        for k in NULL_OK_VERSIONS:
            if body[k] is None and not body.get(f"{k}_null_reason"):
                raise RegistryError(f"{k} is null without {k}_null_reason")
        if not body["code_version"]:
            raise RegistryError("code_version required")

    def register_forecast_abstention(self, family_id: str, body: dict) -> dict:
        """Record that a forecast was considered and NOT registered (unscorable / abstained), with reasons.
        Keeps the denominator honest: abstentions are counted, not silently dropped."""
        for k in ("asset", "question", "information_cutoff", "gate", "reasons", "research_run_sha256", "code_git_commit"):
            if k not in body:
                raise RegistryError(f"forecast abstention missing {k}")
        if not body["reasons"]:
            raise RegistryError("forecast abstention requires reasons")
        return self._register("forecast_abstention", family_id, dict(body), self.latest(family_id)["record_id"] if self.latest(family_id) else None)

    def register_evaluation(self, forecast_record_id: str, body: dict) -> dict:
        """Append an evaluation of a registered forecast. The forecast itself is never edited."""
        from datetime import date
        fc = [e for e in self.entries() if e.get("record_id") == forecast_record_id and e["record_type"] == "forecast"]
        if not fc:
            raise RegistryError(f"unknown forecast {forecast_record_id}")
        fc = fc[0]
        for k in ("evaluated_on", "outcome", "outcome_sources", "score", "scoring_method"):
            if k not in body:
                raise RegistryError(f"evaluation missing {k}")
        if body["evaluated_on"] < fc["evaluation_date"]:
            raise RegistryError("cannot evaluate before the forecast's evaluation_date")
        if body["evaluated_on"] > date.today().isoformat():
            raise RegistryError("evaluated_on in the future")
        if body["outcome"] is None and not body.get("missing_outcome_reason"):
            raise RegistryError("outcome null requires missing_outcome_reason")
        if body["score"] is None and not body.get("score_null_reason"):
            raise RegistryError("score null requires score_null_reason")
        if body["scoring_method"] != fc.get("scoring_method", body["scoring_method"]):
            raise RegistryError("scoring method must match the one registered with the forecast")
        b = dict(body, forecast_record_id=forecast_record_id)
        return self._register("evaluation", f"EVAL:{forecast_record_id}", b, None)
