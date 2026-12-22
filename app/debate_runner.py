"""
The debate flow as three steps over DebateState, independent of HTTP.

Each step reports human-readable stages through `progress`, so the API
can show "Fact-checking your claims..." while it runs. This mirrors the
interactive loop in tests/test_graph.py.
"""

from typing import Callable

from graph.builder import (
    evidence_graph,
    fact_check_graph,
    judge_graph,
    memory_graph,
    memory_update_graph,
    moderator_graph,
    opponent_graph,
    reasoning_analyzer_graph,
    reflection_graph,
)
from graph.enums import DebatePhase
from graph.state import DebateState
from services.debate_service import DebateService


Progress = Callable[[str], None]


class Stage:
    MEMORY = "Recalling what ArguMind knows about you"
    PLANNING = "Moderator is planning the debate"
    FACT_CHECK = "Fact-checking your claims"
    EVIDENCE = "Retrieving evidence"
    OPPONENT = "Opponent is replying"
    JUDGING = "Judge is scoring the debate"
    REFLECTION = "Reflecting on your reasoning"
    ANALYSIS = "Updating your reasoning fingerprint"
    MEMORY_UPDATE = "Saving what ArguMind learned"


def _run(graph, state: DebateState) -> DebateState:
    # graph.invoke returns a dict of the state fields.
    return DebateState(**graph.invoke(state))


def _phase_for_round(round_number: int, total_rounds: int) -> DebatePhase:

    if round_number == 1:
        return DebatePhase.OPENING

    if round_number >= total_rounds:
        return DebatePhase.CLOSING

    return DebatePhase.REBUTTAL


def prepare(state: DebateState, rounds: int, progress: Progress) -> DebateState:
    """Load memory, then plan. Memory first, as agreed in Phase 1."""

    progress(Stage.MEMORY)
    state = _run(memory_graph, state)

    progress(Stage.PLANNING)
    state = _run(moderator_graph, state)

    # The user chose the length; the Moderator's suggestion is ignored.
    state.debate_plan.rounds = rounds
    state.current_round = 1
    state.current_phase = _phase_for_round(1, rounds)

    return state


def is_final_round(state: DebateState) -> bool:
    return state.current_round >= state.debate_plan.rounds


def play_turn(
    state: DebateState,
    user_argument: str,
    progress: Progress,
) -> DebateState:
    """One round. Moves to the next round unless this was the last."""

    state.current_phase = _phase_for_round(
        state.current_round,
        state.debate_plan.rounds,
    )

    state = DebateService.start_turn(state, user_argument)

    progress(Stage.FACT_CHECK)
    state = _run(fact_check_graph, state)

    progress(Stage.EVIDENCE)
    state = _run(evidence_graph, state)

    progress(Stage.OPPONENT)
    state = _run(opponent_graph, state)

    if not is_final_round(state):
        state.current_round += 1

    return state


def finish(state: DebateState, progress: Progress) -> DebateState:
    """Judge, reflect, analyse, and store memories."""

    progress(Stage.JUDGING)
    state = _run(judge_graph, state)

    progress(Stage.REFLECTION)
    state = _run(reflection_graph, state)

    progress(Stage.ANALYSIS)
    state = _run(reasoning_analyzer_graph, state)

    progress(Stage.MEMORY_UPDATE)
    state = _run(memory_update_graph, state)

    state.current_phase = DebatePhase.FINISHED

    return state
