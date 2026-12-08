# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

import genlayer as gl
from genlayer.types import *
import json

# ---------------------------------------------------------------------------
# HanoiTemperatureResolver — GenLayer Builders slot 2 (2026-12-08)
#
# Resolves a yes/no prediction question by reading a stable public data
# source (Open-Meteo archive API) with independent validator consensus.
# Adapted from the verified Prediction Resolver v2 (Bradbury contract
# 0x5D26BD93bab91Ce3084fE7E8785813322323807F, resolved YES / 339 on
# 2026-12-07). Same v0.4.0 runner pin, same v0.4 API, same validator
# tolerance (+/-0.5 C), same error prefixes, same deterministic YES/NO
# derivation. Only the question, coordinates and timezone changed.
#
# Question (constructor args):
#   "Was the maximum temperature in Hanoi on 7 December 2026
#    at least 30.0 degrees Celsius?"
#   target_date = "2026-12-07", threshold_tenths = 300  (30.0 C)
#
# Expected answer (verified 2026-12-08 via the same API):
#   Hanoi 2026-12-07 temperature_2m_max = 30.3 C -> YES / 303.
#
# Design (see ../prediction-resolver/DESIGN.md):
#   - Leader fetches the archive JSON and an LLM extracts the temperature.
#   - Validators independently re-fetch and re-extract, and must agree on
#     the temperature within +/-0.5 C.
#   - The YES/NO outcome is derived DETERMINISTICALLY in contract code from
#     the agreed temperature (observed >= threshold). The LLM extracts, the
#     code decides.
# ---------------------------------------------------------------------------

ERROR_EXPECTED = "[EXPECTED]"    # Business logic (deterministic) — exact match required
ERROR_EXTERNAL = "[EXTERNAL]"    # External API 4xx (deterministic) — exact match required
ERROR_TRANSIENT = "[TRANSIENT]"  # Network/5xx (non-deterministic) — agree if both transient
ERROR_LLM = "[LLM_ERROR]"        # LLM misbehavior — always disagree, force rotation

ARCHIVE_BASE_URL = "https://archive-api.open-meteo.com/v1/archive"
LATITUDE = "21.03"
LONGITUDE = "105.85"
TOLERANCE_TENTHS = 5  # +/-0.5 C, in tenths of a degree


def _build_source_url(target_date: str) -> str:
    return (
        ARCHIVE_BASE_URL
        + "?latitude=" + LATITUDE
        + "&longitude=" + LONGITUDE
        + "&start_date=" + target_date
        + "&end_date=" + target_date
        + "&daily=temperature_2m_max"
        + "&timezone=Asia%2FBangkok"
    )


def _error_text(err) -> str:
    # gl.vm.UserError carries its payload in `.data`; gl.vm.VMError in `.message`.
    if isinstance(err, gl.vm.UserError):
        return err.data if isinstance(err.data, str) else str(err.data)
    if isinstance(err, gl.vm.VMError):
        return err.message
    return ""


def _handle_leader_error(leaders_res, leader_fn) -> bool:
    leader_msg = _error_text(leaders_res)
    try:
        leader_fn()
        return False  # Leader errored, validator succeeded — disagree
    except gl.vm.UserError as e:
        validator_msg = _error_text(e)
        # Deterministic errors: must match exactly
        if validator_msg.startswith(ERROR_EXPECTED) or validator_msg.startswith(ERROR_EXTERNAL):
            return validator_msg == leader_msg
        # Transient: agree if both hit transient failure
        if validator_msg.startswith(ERROR_TRANSIENT) and leader_msg.startswith(ERROR_TRANSIENT):
            return True
        # LLM or unknown: disagree — forces consensus retry
        return False
    except Exception:
        return False


def _parse_llm_temperature(analysis) -> float:
    """Extract the temperature from an LLM response, handling common variations."""
    if not isinstance(analysis, dict):
        raise gl.vm.UserError(f"{ERROR_LLM} Non-dict response: {type(analysis)}")

    raw = analysis.get("temperature_c")
    if raw is None:
        for alt in ("temperature", "max_temp", "max_temperature", "value"):
            if alt in analysis:
                raw = analysis[alt]
                break

    if raw is None:
        raise gl.vm.UserError(f"{ERROR_LLM} Missing 'temperature_c'. Keys: {list(analysis.keys())}")

    try:
        temp = float(str(raw).strip())
    except (ValueError, TypeError):
        raise gl.vm.UserError(f"{ERROR_LLM} Non-numeric temperature: {raw}")

    if temp < -50.0 or temp > 60.0:
        raise gl.vm.UserError(f"{ERROR_LLM} Temperature out of range: {temp}")

    return temp


class HanoiTemperatureResolver(gl.contract.Contract):
    owner: Address
    question: str
    target_date: str
    threshold_tenths: u256
    status: str
    outcome: str
    observed_tenths: u256
    evidence: str
    resolver: Address

    def __init__(self, question: str, target_date: str, threshold_tenths: u256):
        self.owner = gl.message.sender_address
        self.question = question
        self.target_date = target_date
        self.threshold_tenths = threshold_tenths
        self.status = "open"
        self.outcome = ""
        self.observed_tenths = u256(0)
        self.evidence = ""
        self.resolver = gl.message.sender_address

    @gl.public.view
    def get_status(self) -> dict:
        return {
            "question": self.question,
            "target_date": self.target_date,
            "threshold_tenths": int(self.threshold_tenths),
            "status": self.status,
            "outcome": self.outcome,
            "observed_tenths": int(self.observed_tenths),
            "evidence": self.evidence,
        }

    @gl.public.write
    def resolve(self) -> dict:
        if self.status != "open":
            raise gl.vm.UserError(f"{ERROR_EXPECTED} Already resolved: {self.status}")

        # Copy storage to memory: nondet functions cannot access storage.
        target_date = self.target_date
        threshold_tenths = self.threshold_tenths
        url = _build_source_url(target_date)

        def leader_fn():
            res = gl.nondet.web.get(url)
            if res.status >= 400 and res.status < 500:
                raise gl.vm.UserError(f"{ERROR_EXTERNAL} Open-Meteo returned {res.status}")
            if res.status >= 500:
                raise gl.vm.UserError(f"{ERROR_TRANSIENT} Open-Meteo unavailable: {res.status}")
            data = json.loads(res.body.decode("utf-8"))
            prompt = (
                "Extract the daily maximum temperature in degrees Celsius for "
                + target_date
                + " from this Open-Meteo archive JSON. "
                + "Return ONLY JSON: {\"temperature_c\": <number>, "
                + "\"reasoning\": \"<one sentence>\"}. "
                + "JSON: " + json.dumps(data)
            )
            analysis = gl.nondet.exec_prompt(prompt, response_format="json")
            temp = _parse_llm_temperature(analysis)
            # NOTE: the leader result must be calldata-encodable — floats are
            # NOT encodable, so return integer tenths, not the float.
            return {
                "temperature_tenths": int(round(temp * 10)),
                "reasoning": str(analysis.get("reasoning", "")),
            }

        def validator_fn(leaders_res: gl.vm.Result) -> bool:
            if not isinstance(leaders_res, gl.vm.Return):
                return _handle_leader_error(leaders_res, leader_fn)
            validator_result = leader_fn()
            leader_temp = leaders_res.calldata.get("temperature_tenths")
            validator_temp = validator_result.get("temperature_tenths")
            if leader_temp is None or validator_temp is None:
                return False
            try:
                return abs(int(leader_temp) - int(validator_temp)) <= TOLERANCE_TENTHS
            except (TypeError, ValueError):
                return False

        result = gl.vm.run_nondet(leader_fn, validator_fn)

        # Deterministic derivation: the LLM extracts, the code decides.
        observed_tenths = u256(int(result["temperature_tenths"]))
        temp_c = int(observed_tenths) / 10
        outcome = "YES" if observed_tenths >= threshold_tenths else "NO"

        self.status = "resolved"
        self.outcome = outcome
        self.observed_tenths = observed_tenths
        self.evidence = json.dumps(
            {
                "source_url": url,
                "target_date": target_date,
                "temperature_c": temp_c,
                "threshold_tenths": int(threshold_tenths),
                "reasoning": str(result.get("reasoning", "")),
            },
            sort_keys=True,
        )
        self.resolver = gl.message.sender_address

        return {
            "status": self.status,
            "outcome": outcome,
            "observed_tenths": int(observed_tenths),
            "evidence": self.evidence,
        }
