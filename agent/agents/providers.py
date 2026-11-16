"""Provider-neutral LLM interface.

  NullProvider             : LLM unavailable -> every agent abstains (deterministic-only path).
  ReplayProvider           : recorded responses keyed by request_id (sha256 of the canonical request);
                             used for tests and offline reproduction.
  HostSessionProvider      : file queue. Python writes requests/<id>.json; the Grok Bot host session
                             (an interactive or routine-triggered agent turn) writes responses/<id>.json.
                             Model identity is NOT reported by the host -> recorded as "unreported".
  OpenAICompatibleProvider : DISABLED unless an API-key env var is set AND config enabled=true AND a
                             positive spend cap is configured. No key exists on the box (checked
                             2026-10-19); never enabled or exercised.
"""
import hashlib
import json
import os
import time
from pathlib import Path

from ..common.hashchain import canonical_json
from ..common.timeutil import iso_lisbon, iso_utc, now_utc


class ProviderError(Exception):
    reason = "provider_unavailable"


class ProviderUnavailable(ProviderError):
    reason = "provider_unavailable"


class ProviderTimeout(ProviderError):
    reason = "provider_timeout"


class ProviderPending(ProviderError):
    """Request written to the host queue; no answer yet (resume later)."""
    reason = "provider_pending"


class ProviderDisabled(ProviderError):
    reason = "provider_unavailable"


def request_id(req: dict) -> str:
    core = {k: req.get(k) for k in ("role", "spec_version", "prompt_version", "prompt", "packet", "attempt", "previous_errors")}
    return hashlib.sha256(canonical_json(core)).hexdigest()[:24]


class LLMProvider:
    name = "abstract"

    def complete(self, req: dict) -> dict:
        """Return {"output": <raw str or dict>, "provenance": {...}} or raise ProviderError."""
        raise NotImplementedError


class NullProvider(LLMProvider):
    name = "null"

    def complete(self, req):
        raise ProviderUnavailable("no LLM provider configured (NullProvider)")


class ReplayProvider(LLMProvider):
    name = "replay"

    def __init__(self, fixture_dir: Path):
        self.dir = Path(fixture_dir)

    def complete(self, req):
        p = self.dir / f"{request_id(req)}.json"
        if not p.exists():
            raise ProviderUnavailable(f"no replay fixture for request {request_id(req)}")
        r = json.loads(p.read_text())
        r.setdefault("provenance", {})["replayed_by"] = "ReplayProvider"
        return r


class HostSessionProvider(LLMProvider):
    name = "grok-bot-host-session"

    def __init__(self, queue_dir: Path, wait_seconds: float = 0.0, poll: float = 1.0, hold_max_seconds: float = 0.0):
        self.q = Path(queue_dir)
        (self.q / "requests").mkdir(parents=True, exist_ok=True)
        (self.q / "responses").mkdir(parents=True, exist_ok=True)
        self.wait, self.poll = wait_seconds, poll
        # D-152: a responder may park one request (requests/<id>.hold) while a slower answer is produced (key-day
        # DAC debate). The wait then extends up to hold_max_seconds from the call; 0 keeps the old behaviour.
        self.hold_max = float(hold_max_seconds or 0.0)

    def complete(self, req):
        rid = request_id(req)
        resp = self.q / "responses" / f"{rid}.json"
        reqf = self.q / "requests" / f"{rid}.json"
        if not reqf.exists():
            t = now_utc()
            reqf.write_text(json.dumps(dict(req, request_id=rid, written_at_utc=iso_utc(t), written_at_lisbon=iso_lisbon(t),
                                            answer_to=str(resp)), indent=2, sort_keys=True))
        t0 = time.monotonic()
        deadline = t0 + self.wait
        hold = self.q / "requests" / f"{rid}.hold"
        while True:
            if resp.exists():
                r = json.loads(resp.read_text())
                pv = r.setdefault("provenance", {})
                pv.setdefault("provider", self.name)
                pv.setdefault("model", "unreported")
                return r
            if time.monotonic() >= deadline:
                if self.hold_max > 0 and hold.exists() and time.monotonic() < t0 + self.hold_max:
                    time.sleep(self.poll)
                    continue
                if self.wait > 0:
                    raise ProviderTimeout(f"no host response for {rid} within {self.wait}s")
                raise ProviderPending(rid)
            time.sleep(self.poll)


class OpenAICompatibleProvider(LLMProvider):
    name = "openai-compatible"

    def __init__(self, config: dict):
        key_env = config.get("api_key_env")
        if not config.get("enabled"):
            raise ProviderDisabled("OpenAICompatibleProvider disabled by config (enabled != true)")
        if not key_env or not os.environ.get(key_env):
            raise ProviderDisabled(f"API key env var {key_env!r} not set")
        if not (isinstance(config.get("spend_cap_usd"), (int, float)) and config["spend_cap_usd"] > 0):
            raise ProviderDisabled("spend_cap_usd must be a positive number")
        for k in ("base_url", "model", "usd_per_1k_input_tokens", "usd_per_1k_output_tokens", "max_output_tokens"):
            if k not in config:
                raise ProviderDisabled(f"config missing {k}")
        self.c = config
        self.spent = 0.0

    def complete(self, req):  # pragma: no cover - never exercised (no key on the box)
        import urllib.request
        prompt = json.dumps({"instructions": req["prompt"], "packet": req["packet"], "schema": req["output_schema"]})
        est_in = len(prompt) / 4 / 1000 * self.c["usd_per_1k_input_tokens"]
        est_out = self.c["max_output_tokens"] / 1000 * self.c["usd_per_1k_output_tokens"]
        if self.spent + est_in + est_out > self.c["spend_cap_usd"]:
            raise ProviderDisabled("spend cap would be exceeded")
        body = json.dumps({"model": self.c["model"], "max_tokens": self.c["max_output_tokens"], "temperature": 0,
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        r = urllib.request.Request(self.c["base_url"].rstrip("/") + "/chat/completions", body,
                                   {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ[self.c["api_key_env"]]})
        try:
            with urllib.request.urlopen(r, timeout=self.c.get("timeout_s", 60)) as resp:
                d = json.loads(resp.read())
        except TimeoutError as e:
            raise ProviderTimeout(str(e)) from e
        self.spent += est_in + est_out
        return {"output": d["choices"][0]["message"]["content"],
                "provenance": {"provider": self.name, "model": d.get("model", self.c["model"]), "estimated_cost_usd": est_in + est_out}}


def from_config(cfg: dict) -> LLMProvider:
    kind = cfg.get("provider", "null")
    if kind == "null":
        return NullProvider()
    if kind == "replay":
        return ReplayProvider(Path(cfg["fixture_dir"]))
    if kind == "host_session":
        return HostSessionProvider(Path(cfg["queue_dir"]), cfg.get("wait_seconds", 0))
    if kind == "openai_compatible":
        return OpenAICompatibleProvider(cfg)
    raise ValueError(f"unknown provider {kind}")
