#!/usr/bin/env python3
"""Cross-check (NOT a gate, D-173) of the project's deflated Sharpe against ml4t-diagnostic 0.2.1 (MIT, PyPI).
Runs in a separate venv so the project venv stays lean:
  python3 -m venv /workspace/venvs/ml4t-diag && /workspace/venvs/ml4t-diag/bin/pip install -r requirements-crosscheck.txt
  /workspace/venvs/ml4t-diag/bin/python scripts/ml4t_dsr_crosscheck.py
Input: reports/study_ML4T_2026-11-22_series.json + .json; output: reports/study_ML4T_2026-11-22_dsr_crosscheck.json."""
import json
from pathlib import Path

import numpy as np
from ml4t.diagnostic.evaluation.stats.deflated_sharpe_ratio import (deflated_sharpe_ratio,
                                                                    deflated_sharpe_ratio_from_statistics)

ROOT = Path(__file__).resolve().parents[1]
ser = json.loads((ROOT / "reports/study_ML4T_2026-11-22_series.json").read_text())
study = json.loads((ROOT / "reports/study_ML4T_2026-11-22.json").read_text())
months = sorted({m for v in ser.values() for m, _ in v})
names = list(ser)
mat = np.array([[dict(ser[n]).get(m, 0.0) for m in months] for n in names])
srs = np.array([r.mean() / r.std() if r.std() > 0 else 0.0 for r in mat])
best = int(srs.argmax())
own = {f'{t["hypothesis_id"]}|q{t["config"]["quantile"]}': t["dsr"] for t in study["trials"]}
x = np.array([v for _, v in ser[names[best]]])
raw_k = deflated_sharpe_ratio([np.array([v for _, v in ser[n]]) for n in names], frequency="monthly")
keff = deflated_sharpe_ratio(mat.T, frequency="monthly", correlation_method="effective_rank")
k221 = deflated_sharpe_ratio_from_statistics(observed_sharpe=float(x.mean() / x.std()), n_samples=len(x),
                                             n_trials=study["dsr_n_trials"], variance_trials=float(study["var_trial_sr_pp"]),
                                             skewness=float(((x - x.mean()) ** 3).mean() / x.std() ** 3),
                                             excess_kurtosis=float(((x - x.mean()) ** 4).mean() / x.std() ** 4 - 3),
                                             frequency="monthly")
out = {"best_trial": names[best], "project_dsr": own[names[best]],
       "ml4t_dsr_raw_k24": {"probability": raw_k.probability, "expected_max_sharpe": raw_k.expected_max_sharpe},
       "ml4t_dsr_k_eff": {"probability": keff.probability, "n_trials_effective": keff.n_trials_effective},
       "ml4t_dsr_k221_same_variance": {"probability": k221.probability, "expected_max_sharpe": k221.expected_max_sharpe},
       "note": "cross-check only; the project gate is agent.backtest.stats.deflated_sharpe (n_trials=221)"}
(ROOT / "reports/study_ML4T_2026-11-22_dsr_crosscheck.json").write_text(json.dumps(out, indent=1, default=float))
print(json.dumps(out, indent=1, default=float))
