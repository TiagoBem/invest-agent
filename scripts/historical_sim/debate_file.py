"""File-queue debate for the advanced daily clock.

Each session writes debate_queue/<YYYY-MM-DD>/packet.json and waits up to N seconds
for response.json. There is no API key and no paid call in this process. A 2026 model
that answers is marked parametric_leakage_risk because it can know events after as_of
even when the packet is clean. A timeout or a bad file does not invent a transcript.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from agent.agents.providers import ProviderError, ProviderTimeout
from agent.core.pit import LeakageError

from agent.debate.role_rules import HOST_PROMPT_LINE

PROMPT = (
    "Use ONLY the JSON packet and the labeled M0 proposal. Do not use events after as_of. "
    "Do not invent prices, news, or GDELT/IEX rows. If a channel is listed in gaps, it is missing. "
    "Return response.json with blind_p (before the challenger), challenger (one material objection), "
    "judge_p, m0_pre, m0_post, change_reason (required if the two M0 probabilities differ), "
    "new_evidence (ids that appear in this packet; empty if none), and lesson (one operational sentence). "
    + HOST_PROMPT_LINE
)

RESPONSE_SCHEMA = {
    "blind_p": "number in [0, 1], probability the next published JKP US market excess month is positive, before the challenger",
    "challenger": "string, one material objection that cites this packet only",
    "judge_p": "number in [0, 1], judge probability after the challenger",
    "m0_pre": "number in [0, 1], metacognition pre-debate probability (alias pre_debate_p)",
    "m0_post": "number in [0, 1], metacognition post-debate probability (alias post_debate_p)",
    "change_reason": "string, required when m0_pre and m0_post differ, else empty",
    "new_evidence": "array of strings. Each id must occur in this packet. Empty means no new evidence",
    "lesson": "string, one lesson the live paper routine may read. No price or date after as_of",
}

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MAX_TEXT = 4000


class DebateMalformed(ProviderError):
    reason = "debate_malformed"

    def __init__(self, message: str):
        super().__init__(message)
        self.detail = message


def _prob(raw: dict, *keys: str) -> float:
    for key in keys:
        if key not in raw or raw[key] is None:
            continue
        try:
            value = float(raw[key])
        except (TypeError, ValueError) as e:
            raise DebateMalformed(f"{key} is not a number") from e
        if value != value or value in (float("inf"), float("-inf")) or not (0.0 <= value <= 1.0):
            raise DebateMalformed(f"{key} outside [0, 1]")
        return value
    raise DebateMalformed(f"missing {' or '.join(keys)}")


def _text(raw: dict, key: str, *, required: bool) -> str:
    value = raw.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise DebateMalformed(f"{key} must be a string")
    text = value.strip()
    if required and not text:
        raise DebateMalformed(f"{key} is empty")
    if len(text) > _MAX_TEXT:
        raise DebateMalformed(f"{key} longer than {_MAX_TEXT} characters")
    return text


def validate_response(raw: dict, packet: dict, m0_proposal: dict | None, as_of: str) -> dict:
    """Allow-list the response. Drop every other field so a price blob cannot enter the ledger."""
    if not isinstance(raw, dict):
        raise DebateMalformed("response is not an object")
    day = as_of[:10]
    if "as_of" in raw and raw["as_of"] is not None:
        echoed = str(raw["as_of"])
        if echoed[:10] != day and echoed != as_of:
            raise DebateMalformed("response as_of does not match the packet")
    for point in packet.get("mkt_tail") or []:
        pub = point.get("pub")
        if pub and pub > as_of:
            raise LeakageError(f"packet mkt_tail pub {pub} after {as_of}")
    for row in packet.get("experience_tail") or []:
        reveal = row.get("reveal_at")
        if reveal and reveal > as_of:
            raise LeakageError(f"experience reveal {reveal} after {as_of}")
    blind_p = _prob(raw, "blind_p", "blind_p_up")
    judge_p = None
    judge_note = ""
    if any(k in raw and raw[k] is not None for k in ("judge_p", "judge_p_up")):
        judge_p = _prob(raw, "judge_p", "judge_p_up")
    elif "judge" in raw and isinstance(raw.get("judge"), (int, float)) and not isinstance(raw.get("judge"), bool):
        judge_p = _prob(raw, "judge")
    elif isinstance(raw.get("judge"), str):
        judge_note = _text(raw, "judge", required=True)
    if judge_p is None:
        raise DebateMalformed("missing judge_p (judge text alone is not a probability)")
    m0_pre = _prob(raw, "m0_pre", "pre_debate_p")
    m0_post = _prob(raw, "m0_post", "post_debate_p")
    challenger = _text(raw, "challenger", required=True)
    lesson = _text(raw, "lesson", required=True)
    change_reason = _text(raw, "change_reason", required=False) if "change_reason" in raw else ""
    for found in _DATE.findall(lesson):
        if found > day:
            raise DebateMalformed(f"lesson mentions a date after as_of ({found})")
    for found in _DATE.findall(challenger):
        if found > day:
            raise DebateMalformed(f"challenger mentions a date after as_of ({found})")
    evidence = []
    raw_ev = raw.get("new_evidence") or []
    if not isinstance(raw_ev, list):
        raise DebateMalformed("new_evidence must be a list")
    haystack = json.dumps({"packet": packet, "m0_proposal": m0_proposal}, sort_keys=True, default=str)
    for item in raw_ev:
        if not isinstance(item, str) or not item.strip():
            raise DebateMalformed("new_evidence entries must be non-empty strings")
        ident = item.strip()
        if ident not in haystack:
            raise DebateMalformed(f"new_evidence {ident!r} is not in the packet")
        evidence.append(ident)
    roles = None
    if "roles" in raw and raw.get("roles") is not None:
        from agent.debate.contracts import SchemaError, validate_lived_roles
        try:
            roles = validate_lived_roles(raw.get("roles"))
        except SchemaError as exc:
            raise DebateMalformed(f"roles failed schema: {exc}") from exc
    model = raw.get("model") if isinstance(raw.get("model"), str) else "unreported"
    lowered = model.lower()
    if "key" in lowered or "secret" in lowered or "sk-" in lowered or "token" in lowered:
        model = "redacted"
    return {
        "blind_p": blind_p,
        "challenger": challenger,
        "judge_p": judge_p,
        "judge_note": judge_note,
        "m0_pre": m0_pre,
        "m0_post": m0_post,
        "change_reason": change_reason,
        "new_evidence": evidence,
        "lesson": lesson,
        "model": model[:120],
        **({"roles": roles} if roles is not None else {}),
    }


class FileDebateProvider:
    """Write the packet, poll for response.json, return the allow-listed fields."""

    name = "file_debate"

    def __init__(self, queue_dir: Path, wait_seconds: float = 30.0, poll: float = 0.25):
        self.queue_dir = Path(queue_dir)
        self.wait_seconds = float(wait_seconds)
        self.poll = float(poll)

    def complete(self, req: dict) -> dict:
        packet = req.get("packet")
        if not isinstance(packet, dict) or not packet.get("as_of"):
            raise DebateMalformed("request has no packet.as_of")
        as_of = str(packet["as_of"])
        day = as_of[:10]
        folder = self.queue_dir / day
        folder.mkdir(parents=True, exist_ok=True)
        body = {
            "schema": "historical_sim_debate_packet/1",
            "as_of": as_of,
            "prompt": PROMPT,
            "response_schema": RESPONSE_SCHEMA,
            "response_path": "response.json",
            "packet": packet,
            "m0_proposal": req.get("m0_proposal"),
            "rules": "Use only this file. Do not invent prices or news. Missing channels are the gaps list.",
            "intelligence": HOST_PROMPT_LINE,
        }
        target = folder / "packet.json"
        tmp = folder / "packet.json.tmp"
        tmp.write_text(json.dumps(body, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
        os.replace(tmp, target)
        response_path = folder / "response.json"
        deadline = time.monotonic() + self.wait_seconds
        while True:
            if response_path.exists():
                try:
                    raw = json.loads(response_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    if time.monotonic() >= deadline:
                        raise DebateMalformed("response.json is not valid JSON")
                    time.sleep(self.poll)
                    continue
                parsed = validate_response(raw, packet, req.get("m0_proposal"), as_of)
                return {
                    "output": parsed,
                    "provenance": {
                        "provider": self.name,
                        "model": parsed.get("model") or "unreported",
                        "response_path": str(response_path),
                        "parametric_leakage_risk": True,
                    },
                }
            if time.monotonic() >= deadline:
                raise ProviderTimeout("debate_timeout")
            time.sleep(self.poll)
