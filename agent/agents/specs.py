import json
from pathlib import Path

SPEC_DIR = Path(__file__).parent / "specs"
ORDER = ["fundamental_analyst", "red_team", "risk_manager", "forecast_auditor", "coordinator"]
# Daily intelligence report roles (t9u). forecast_auditor is shared.
DAILY = ["macro_analyst", "quant_analyst", "technical_analyst", "geopolitical_analyst", "news_verifier", "portfolio_analyst",
         "challenger", "risk_officer", "forecast_auditor", "executive_synthesis"]
DAILY_DEPS = {"macro_analyst": [], "quant_analyst": [], "technical_analyst": [], "geopolitical_analyst": [], "news_verifier": [],
              "portfolio_analyst": [], "challenger": ["macro_analyst", "quant_analyst"],
              "risk_officer": ["macro_analyst", "quant_analyst"], "forecast_auditor": ["risk_officer"],
              "executive_synthesis": [r for r in DAILY if r != "executive_synthesis"]}
ALL = ORDER + [r for r in DAILY if r not in ORDER]
REQUIRED_KEYS = ["role", "spec_version", "prompt_version", "claim_id_prefix", "scope", "allowed_tools", "evidence_kinds",
                 "required_evidence", "output_schema", "prohibited", "abstention_conditions", "metrics", "prompt"]


def load(role: str) -> dict:
    s = json.loads((SPEC_DIR / f"{role}.json").read_text())
    missing = [k for k in REQUIRED_KEYS if k not in s]
    if missing:
        raise ValueError(f"spec {role} missing {missing}")
    return s


def load_all() -> dict:
    return {r: load(r) for r in ALL}
