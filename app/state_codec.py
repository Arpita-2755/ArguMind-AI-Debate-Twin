"""
DebateState <-> JSON, for the debates.state_json column.

state.metadata holds a mix of plain values and Pydantic objects, some
keyed by round number. Typed keys are listed below; any other value
must already be plain JSON, otherwise encoding fails loudly instead of
silently dropping data.
"""

import json

from graph.enums import DebatePhase
from graph.state import DebateState
from schemas.debate_plan import DebatePlan
from schemas.debate_turn import DebateTurn
from schemas.evidence import Evidence
from schemas.fact_check import FactCheckReport
from schemas.judge_result import JudgeResult
from schemas.reasoning_fingerprint import ReasoningFingerprint
from schemas.reflection import ReflectionResult
from schemas.tool_calling import ToolResult


# metadata key -> model, for single objects
_MODEL_KEYS = {
    "reflection": ReflectionResult,
    "reasoning_fingerprint": ReasoningFingerprint,
}

# metadata key -> model, for {round_number: object}
_ROUND_MODEL_KEYS = {
    "fact_checks": FactCheckReport,
}

# metadata keys shaped {round_number: plain JSON}
_ROUND_PLAIN_KEYS = {"evidence_log"}

STATE_VERSION = 1


def _encode_metadata(metadata: dict) -> dict:

    encoded = {}

    for key, value in metadata.items():

        if value is None:
            encoded[key] = None

        elif key in _MODEL_KEYS:
            encoded[key] = value.model_dump(mode="json")

        elif key in _ROUND_MODEL_KEYS:
            encoded[key] = {
                str(round_number): item.model_dump(mode="json")
                for round_number, item in value.items()
            }

        elif key in _ROUND_PLAIN_KEYS:
            encoded[key] = {
                str(round_number): item
                for round_number, item in value.items()
            }

        else:
            try:
                json.dumps(value)
            except TypeError as error:
                raise TypeError(
                    f"state.metadata[{key!r}] is a {type(value).__name__}, "
                    "which the state codec doesn't know how to store. "
                    "Register it in app/state_codec.py."
                ) from error

            encoded[key] = value

    return encoded


def _decode_metadata(encoded: dict) -> dict:

    metadata = {}

    for key, value in encoded.items():

        if value is None:
            metadata[key] = None

        elif key in _MODEL_KEYS:
            metadata[key] = _MODEL_KEYS[key].model_validate(value)

        elif key in _ROUND_MODEL_KEYS:
            metadata[key] = {
                int(round_number): _ROUND_MODEL_KEYS[key].model_validate(item)
                for round_number, item in value.items()
            }

        elif key in _ROUND_PLAIN_KEYS:
            metadata[key] = {
                int(round_number): item
                for round_number, item in value.items()
            }

        else:
            metadata[key] = value

    return metadata


def encode_state(state: DebateState) -> dict:

    return {
        "version": STATE_VERSION,
        "topic": state.topic,
        "user_stance": state.user_stance,
        "ai_stance": state.ai_stance,
        "current_phase": state.current_phase.value,
        "current_round": state.current_round,
        "debate_plan": (
            state.debate_plan.model_dump(mode="json")
            if state.debate_plan
            else None
        ),
        "debate_history": [
            turn.model_dump(mode="json") for turn in state.debate_history
        ],
        "retrieved_evidence": [
            item.model_dump(mode="json") for item in state.retrieved_evidence
        ],
        "tool_outputs": [
            item.model_dump(mode="json") for item in state.tool_outputs
        ],
        "judge_result": (
            state.judge_result.model_dump(mode="json")
            if state.judge_result
            else None
        ),
        "metadata": _encode_metadata(state.metadata),
    }


def decode_state(data: dict) -> DebateState:

    if data.get("version") != STATE_VERSION:
        raise ValueError(f"Unsupported debate state version: {data.get('version')}")

    return DebateState(
        topic=data["topic"],
        user_stance=data["user_stance"],
        ai_stance=data["ai_stance"],
        current_phase=DebatePhase(data["current_phase"]),
        current_round=data["current_round"],
        debate_plan=(
            DebatePlan.model_validate(data["debate_plan"])
            if data["debate_plan"]
            else None
        ),
        debate_history=[
            DebateTurn.model_validate(turn) for turn in data["debate_history"]
        ],
        retrieved_evidence=[
            Evidence.model_validate(item) for item in data["retrieved_evidence"]
        ],
        tool_outputs=[
            ToolResult.model_validate(item) for item in data["tool_outputs"]
        ],
        judge_result=(
            JudgeResult.model_validate(data["judge_result"])
            if data["judge_result"]
            else None
        ),
        metadata=_decode_metadata(data["metadata"]),
    )
