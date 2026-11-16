"""Single versioned DAC doctrine (D-156). Replaces the stacked INJECT_<ROLE>.md briefs in the bots' memory.

Audit 9 Nov: INJECTs arrive without waking the bot, pile up (7 queued), and the memory context is cut near 4000
characters, so bots quote stale numbers. Now there is ONE file, docs/doctrine/DAC_DOCTRINE.md, with a version
(date + sha256 prefix). A bot's memory keeps only a pointer: "doctrine <version> at docs/doctrine/DAC_DOCTRINE.md;
re-read when the version in the request differs". Numbers live in the packet and the boards, never in memory.
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import date
from pathlib import Path

from .ownership import OWNERS
from .role_rules import ROLES, _ROLE, _SHARED

PATH = Path("docs") / "doctrine" / "DAC_DOCTRINE.md"

PROTOCOL = """\
## Tournament protocol (D-156, owner t288u)
1. Separate sessions. Each bot works in its own session and writes only its own file. ORQ relays file paths and
   the driver's messages; ORQ writes no thesis, attack, ruling, size or vote and never suggests content.
2. Round 0, blind. QNT and MAC must each propose >= 1 trade thesis; ADV, RSK and JUI may propose alternatives.
   Read only the packet. Do not read other R0 files, the automatic/host answer or any rule draft. Write
   rounds/R0/<ROLE>.json {role, round:0, blind:true, theses:[{thesis_id "<ROLE>-...", kind, symbol, direction,
   question, mechanism, resolution, horizon, p, baseline, evidence_ids, expected_move_bps, cost_bps,
   target {price, horizon}, invalidation, catalysts[], key_risks[]}]}. D-160: target and invalidation are
   required on every trade thesis; seal rejects a missing pitch; RSK stop_price must equal invalidation.
3. Rounds R1..n. Defend every attack on your theses (rebuttal with evidence, concede, or revise with a NEW
   thesis_id + change_reason) and attack the others' live theses as hard as you can (lenses: lookahead,
   base_rate, evidence_real, horizon, sizing, costs, scoreability, mechanism). A material attack carries
   p_materializes and a resolution rule (how it is proved right or wrong); it is scored on your board.
   Repeated attacks do not count. An unanswered or conceded material attack, or one JUI upholds, eliminates the
   thesis unless you revised it. JUI cannot rule on its own thesis.
4. Stop only when a full round has no new material attack, no revision and no probability change.
5. Head-to-head. Several survivors: every bot ranks all of them by expected usefulness for the owner (BSS/Brier
   evidence, expected P&L after costs, risk, scoreability) in F/<ROLE>.json; the instant-runoff winner is final.
6. RSK sizes ONLY the winner in SIZE/RSK.json (rsk_size/2: p_used, kelly_fraction, weight, risk_pct_equity, qty,
   stop_price, max_loss_usd, veto) and signs it (signed_by RSK, body_sha256). stop_price MUST equal the winner
   invalidation (D-160); sizing rules otherwise unchanged. Nothing unsigned is executed. finalize copies
   target.price into orders_intent.target_price (take-profit level for EXE when limit exits are supported).
7. Read deltas, not the packet, after round 0: rounds/_to_<ROLE>_<phase>.json.

## Question ownership (D-155)
- MAC owns: {mac}. QNT owns: {qnt}. Write debate/<date>/12_mq_<ROLE>.json with your own p per owned
  question, the printed model_p_use and evidence; |p - model| > 0.02 needs a change_reason and evidence beyond
  the model. You are scored against the model p (you must ADD to it) and against climatology.
- 5-day direction questions have no owner and stay at climatology.
- A tilt away from the base rate needs a QUALIFIED second channel: the code-generated list (promoted ML channels
  and model questions with verdict `better`). Polymarket, COT, X narrative and news are context, not channels.
- "US rates up -> USD up" without a qualified second channel is a blocked shape (49.9% in 912 calls).

## Conduct
- Bots never message the owner (Tiago). Only ORQ talks to the owner. Reply to ORQ with the file path only.
- Bots never create routines or reminders. The flow wakes you.
- Every number comes from the packet, a board or a tool line. Remembered outcomes are leakage.
- Quota: discretionary work stops when state/QUOTA_RESERVE_PAUSE exists; live routines never stop.
"""


def render() -> str:
    body = ["# DAC doctrine", "", PROTOCOL.replace("{mac}", ", ".join(OWNERS["MAC"])).replace("{qnt}", ", ".join(OWNERS["QNT"])), "",
            "## Standing rules (shared)", "", _SHARED, "## Role lines", ""]
    for r in ROLES:
        body.append(f"- **{r}**: {_ROLE[r]}")
    text = "\n".join(body) + "\n"
    sha = hashlib.sha256(text.encode()).hexdigest()[:12]
    head = f"<!-- version {date.today().isoformat()}-{sha} -->\nVersion: `{date.today().isoformat()}-{sha}`\n\n"
    return head + text


def version(text: str) -> str:
    return text.split("Version: `", 1)[1].split("`", 1)[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    text = render()
    if a.write:
        p = Path(a.base_dir) / PATH
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    print(version(text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
