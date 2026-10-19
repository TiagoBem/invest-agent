"""Experiment registry (hash-chained JSONL): an experiment must be declared
(hypothesis, acceptance rule, in-sample and out-of-sample windows) BEFORE any
run; every configuration run is recorded, so the number of trials is always
disclosed and feeds the deflated Sharpe ratio."""
from pathlib import Path
from statistics import pvariance

from ..common import hashchain
from ..common.timeutil import iso_lisbon, iso_utc, now_utc


class ExperimentError(Exception):
    pass


class ExperimentRegistry:
    def __init__(self, path: Path):
        self.path = Path(path)

    def entries(self):
        return hashchain.read_entries(self.path)

    def _append(self, rec):
        t = now_utc()
        rec.update(created_at_utc=iso_utc(t), created_at_lisbon=iso_lisbon(t))
        return hashchain.append(self.path, rec)

    def declare(self, experiment_id, hypothesis, acceptance_rule, in_sample, out_of_sample, data_description,
                synthetic: bool):
        if any(e["record_type"] == "experiment" and e["experiment_id"] == experiment_id for e in self.entries()):
            raise ExperimentError("experiment already declared")
        if not (hypothesis and acceptance_rule):
            raise ExperimentError("hypothesis and acceptance rule must be stated before running")
        if out_of_sample and in_sample and out_of_sample[0] <= in_sample[1]:
            raise ExperimentError("out-of-sample window must start after the in-sample window")
        return self._append({"record_type": "experiment", "experiment_id": experiment_id, "hypothesis": hypothesis,
                             "acceptance_rule": acceptance_rule, "in_sample": in_sample, "out_of_sample": out_of_sample,
                             "data_description": data_description, "synthetic": synthetic})

    def record_run(self, experiment_id, config: dict, window: str, metrics: dict, code_version: str):
        if not any(e["record_type"] == "experiment" and e["experiment_id"] == experiment_id for e in self.entries()):
            raise ExperimentError("declare the experiment first")
        if window not in ("in_sample", "out_of_sample"):
            raise ExperimentError("window must be in_sample or out_of_sample")
        runs = self.runs(experiment_id)
        if window == "in_sample" and any(r["window"] == "out_of_sample" for r in runs):
            raise ExperimentError("in-sample tuning after the out-of-sample look is not allowed (declare a new experiment)")
        return self._append({"record_type": "run", "experiment_id": experiment_id, "config": config, "window": window,
                             "metrics": metrics, "code_version": code_version, "trial_number": len(runs) + 1})

    def runs(self, experiment_id):
        return [e for e in self.entries() if e["record_type"] == "run" and e["experiment_id"] == experiment_id]

    def disclosure(self, experiment_id) -> dict:
        runs = self.runs(experiment_id)
        srs = [r["metrics"].get("sharpe_pp") for r in runs if r["metrics"].get("sharpe_pp") is not None]
        return {"experiment_id": experiment_id, "n_trials": len(runs),
                "n_out_of_sample_runs": sum(r["window"] == "out_of_sample" for r in runs),
                "var_trial_sharpe_pp": pvariance(srs) if len(srs) > 1 else 0.0,
                "note": "all configurations tried are counted; use n_trials in deflated_sharpe"}

    def verify(self):
        return hashchain.verify(self.path)
