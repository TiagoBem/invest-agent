"""Pre-registered, chronological out-of-sample comparisons of forecasting methods; promotion gate;
active-config records with owner approval; rollback by a new record; degradation monitoring.

Experiment protocol (enforced):
  1. declare(): incumbent, candidate, scoring method, chronological split (train_end < test_start),
     and acceptance criteria are fixed BEFORE any result. declared_at is recorded.
  2. evaluate(): only cases whose information_cutoff >= test_start AND whose forecasts were created after
     declared_at count (others are excluded and counted). Paired loss differences incumbent - candidate.
     One result per experiment; a second look needs a new experiment (counted in n_experiments).
  3. Pass iff n >= min_n, mean improvement >= min_mean_improvement, bootstrap CI lower bound > 0 and,
     if required, the candidate also beats the simple baseline on the same cases.
  4. promote(): only from a passed result -> promotion record (eligible). activate(): needs approved_by.
  5. rollback(): new active_config record pointing to a previously active config; nothing is rewritten.
  6. monitor(): rolling loss of the active config vs its reference; alert recommends rollback (never automatic)."""
import random
from datetime import datetime

from .log import LearningError, LearningLog

CRITERIA_KEYS = ("min_n", "min_mean_improvement", "ci_level", "n_boot", "seed", "must_beat_baseline")


def _dt(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise LearningError(f"naive timestamp {s}")
    return d


def bootstrap_mean_ci(xs, n_boot=2000, level=0.95, seed=12345):
    rng = random.Random(seed)
    n = len(xs)
    means = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    a = (1 - level) / 2
    return means[int(a * n_boot)], means[min(n_boot - 1, int((1 - a) * n_boot))]


class Experiments:
    def __init__(self, log: LearningLog):
        self.log = log

    def _exp(self, eid):
        es = [e for e in self.log.entries("experiment") if e["experiment_id"] == eid]
        if not es:
            raise LearningError(f"experiment {eid} not declared")
        return es[0]

    def declare(self, experiment_id, hypothesis, incumbent, candidate, scoring_method, train_end, test_start, criteria: dict):
        if any(e["experiment_id"] == experiment_id for e in self.log.entries("experiment")):
            raise LearningError("experiment already declared")
        missing = [k for k in CRITERIA_KEYS if k not in criteria]
        if missing or not hypothesis:
            raise LearningError(f"criteria incomplete {missing} or no hypothesis")
        if _dt(test_start) <= _dt(train_end):
            raise LearningError("test window must start after the training window ends (chronological split)")
        if incumbent == candidate:
            raise LearningError("candidate must differ from incumbent")
        return self.log.append("experiment", {"experiment_id": experiment_id, "hypothesis": hypothesis, "incumbent": incumbent,
                                              "candidate": candidate, "scoring_method": scoring_method, "train_end": train_end,
                                              "test_start": test_start, "criteria": criteria,
                                              "declared_at": self.log.now().isoformat()})

    def evaluate(self, experiment_id, cases: list[dict]):
        """cases: {case_id, information_cutoff, forecast_created_at, incumbent_loss, candidate_loss, baseline_loss}"""
        e = self._exp(experiment_id)
        if any(r["experiment_id"] == experiment_id for r in self.log.entries("experiment_result")):
            raise LearningError("experiment already evaluated; declare a new experiment for another look")
        c = e["criteria"]
        ts, decl = _dt(e["test_start"]), _dt(e["declared_at"])
        used, excluded = [], {"before_test_start": 0, "created_before_declaration": 0, "incomplete": 0}
        for x in cases:
            if x.get("incumbent_loss") is None or x.get("candidate_loss") is None:
                excluded["incomplete"] += 1
            elif _dt(x["information_cutoff"]) < ts:
                excluded["before_test_start"] += 1
            elif _dt(x["forecast_created_at"]) < decl:
                excluded["created_before_declaration"] += 1
            else:
                used.append(x)
        d = [x["incumbent_loss"] - x["candidate_loss"] for x in used]
        n = len(d)
        res = {"experiment_id": experiment_id, "n": n, "excluded": excluded, "criteria": c}
        if n == 0:
            res.update(passed=False, reasons=["no eligible out-of-sample cases"], mean_improvement=None, ci=None)
        else:
            mean = sum(d) / n
            lo, hi = bootstrap_mean_ci(d, c["n_boot"], c["ci_level"], c["seed"])
            reasons = []
            if n < c["min_n"]:
                reasons.append(f"n={n} < min_n={c['min_n']}")
            if mean < c["min_mean_improvement"]:
                reasons.append("mean improvement below threshold")
            if lo <= 0:
                reasons.append("CI lower bound not above zero")
            cand_mean = sum(x["candidate_loss"] for x in used) / n
            base = [x.get("baseline_loss") for x in used]
            base_mean = None if any(b is None for b in base) else sum(base) / n
            if c["must_beat_baseline"]:
                if base_mean is None:
                    reasons.append("baseline loss missing on some cases")
                elif cand_mean >= base_mean:
                    reasons.append("candidate does not beat the simple baseline")
            res.update(passed=not reasons, reasons=reasons, mean_improvement=mean, ci=[lo, hi],
                       candidate_mean_loss=cand_mean, baseline_mean_loss=base_mean,
                       incumbent_mean_loss=sum(x["incumbent_loss"] for x in used) / n,
                       case_ids=[x["case_id"] for x in used])
        return self.log.append("experiment_result", res)

    # ---------------------------------------------------------------- promotion / activation
    def promote(self, experiment_id):
        e = self._exp(experiment_id)
        r = [x for x in self.log.entries("experiment_result") if x["experiment_id"] == experiment_id]
        if not r:
            raise LearningError("no result for this experiment")
        if not r[0]["passed"]:
            raise LearningError(f"promotion refused: criteria not met ({'; '.join(r[0]['reasons'])})")
        return self.log.append("promotion", {"experiment_id": experiment_id, "config_id": e["candidate"],
                                             "replaces": e["incumbent"], "status": "eligible_for_activation"})

    def active(self):
        acts = self.log.entries("active_config")
        return acts[-1] if acts else None

    def activate(self, config_id, approved_by: str, initial_reason: str | None = None):
        if not approved_by:
            raise LearningError("activation needs an owner approval (approved_by)")
        prom = [p for p in self.log.entries("promotion") if p["config_id"] == config_id]
        cur = self.active()
        if cur is None:
            if not (prom or initial_reason):
                raise LearningError("first activation needs a promotion or an initial_reason")
        elif not prom:
            raise LearningError(f"{config_id} has no passed promotion")
        return self.log.append("active_config", {"config_id": config_id, "approved_by": approved_by,
                                                 "previous": cur["config_id"] if cur else None,
                                                 "basis": prom[-1]["experiment_id"] if prom else f"initial: {initial_reason}",
                                                 "kind": "activation"})

    def rollback(self, to_config_id, reason, approved_by):
        if not (reason and approved_by):
            raise LearningError("rollback needs a reason and approved_by")
        hist = [a["config_id"] for a in self.log.entries("active_config")]
        if to_config_id not in hist[:-1]:
            raise LearningError("can only roll back to a previously active config")
        return self.log.append("active_config", {"config_id": to_config_id, "approved_by": approved_by, "previous": hist[-1],
                                                 "basis": f"rollback: {reason}", "kind": "rollback"})

    def monitor(self, recent_losses: list[float], reference_mean_loss: float, tolerance: float = 0.1, min_n: int = 20):
        cur = self.active()
        if cur is None:
            raise LearningError("no active config")
        n = len(recent_losses)
        mean = sum(recent_losses) / n if n else None
        if n < min_n:
            status = "insufficient_data"
        elif mean > reference_mean_loss * (1 + tolerance):
            status = "degraded"
        else:
            status = "ok"
        body = {"config_id": cur["config_id"], "n": n, "recent_mean_loss": mean, "reference_mean_loss": reference_mean_loss,
                "tolerance": tolerance, "min_n": min_n, "status": status}
        if status == "degraded":
            body["recommended_action"] = (f"owner review; rollback to {cur['previous']}" if cur.get("previous")
                                          else "owner review; no previous config to roll back to")
        return self.log.append("monitor_check", body)
