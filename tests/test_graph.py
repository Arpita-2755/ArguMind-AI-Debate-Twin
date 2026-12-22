import os

from graph.builder import (memory_graph, evidence_graph, fact_check_graph, moderator_graph, opponent_graph, judge_graph, reflection_graph, reasoning_analyzer_graph, memory_update_graph)
from graph.state import DebateState
from graph.enums import DebatePhase
from services.debate_service import DebateService


print("Creating state...")


state = DebateState(
    topic="Should AI replace software engineers?",
    user_stance="Support",
    ai_stance="Oppose",
    current_phase=DebatePhase.OPENING,
)

state.metadata["user_id"] = os.getenv(
    "ARGUMIND_TEST_USER_ID",
    "graph-test-user"
)


# ==========================================
# MEMORY (once, before the debate starts)
# ==========================================

print("\nLoading reasoning memory...\n")

result = memory_graph.invoke(state)

state = DebateState(**result)

print(state.metadata["memory_context"])


# ==========================================
# MODERATOR
# ==========================================

print("\nInvoking moderator...\n")

result = moderator_graph.invoke(state)

state = DebateState(**result)


print("\n========== GENERATED PLAN ==========\n")
print(state.debate_plan)


# ==========================================
# TEST MODE
# ==========================================

state.debate_plan.rounds = 3

print(
    f"\nTEST MODE: Running "
    f"{state.debate_plan.rounds} rounds."
)


# ==========================================
# DEBATE LOOP
# ==========================================

while True:

    print(
        f"\n\n================ ROUND "
        f"{state.current_round} / "
        f"{state.debate_plan.rounds} "
        f"================\n"
    )


    # --------------------------------------
    # USER
    # --------------------------------------

    user_argument = input("Your argument: ")


    # --------------------------------------
    # STORE USER TURN
    # --------------------------------------

    state = DebateService.start_turn(
        state,
        user_argument
    )


    # --------------------------------------
    # FACT CHECK of the user's claims (tools)
    # --------------------------------------

    result = fact_check_graph.invoke(state)

    state = DebateState(**result)

    report = state.metadata.get("fact_checks", {}).get(state.current_round)

    if report and report.checks:

        print("\n========== FACT CHECK ==========\n")

        for check in report.checks:
            print(f"- {check.verdict.value.upper()}: {check.claim}")
            print(f"  {check.explanation}")


    # --------------------------------------
    # EVIDENCE (RAG) for this turn
    # --------------------------------------

    result = evidence_graph.invoke(state)

    state = DebateState(**result)

    if state.retrieved_evidence:

        print("\n========== EVIDENCE ==========\n")

        for number, item in enumerate(state.retrieved_evidence, start=1):
            print(
                f"[E{number}] {item.title} "
                f"({item.relevance_score:.2f}) {item.source}"
            )


    # --------------------------------------
    # OPPONENT
    # --------------------------------------

    result = opponent_graph.invoke(state)

    state = DebateState(**result)


    print("\n========== OPPONENT ==========\n")

    print(
        state.debate_history[-1].opponent_argument
    )


    # --------------------------------------
    # CHECK FINAL ROUND
    # --------------------------------------

    if state.current_round >= state.debate_plan.rounds:

        break


    # --------------------------------------
    # NEXT ROUND
    # --------------------------------------

    state.current_round += 1
# ==========================================
# JUDGE
# ==========================================

print("\n\nInvoking judge...\n")

result = judge_graph.invoke(state)

state = DebateState(**result)


print("\n========== JUDGE RESULT ==========\n")

print(state.judge_result)

# REFLECTION

print("\n\nInvoking reflection...\n")

result = reflection_graph.invoke(state)

state = DebateState(**result)

print("\n========== REFLECTION ==========\n")

print(state.metadata["reflection"])

# REASONING ANALYZER

print("\n\nInvoking reasoning analyzer...\n")

result = reasoning_analyzer_graph.invoke(state)
state = DebateState(**result)

print("\n========== REASONING FINGERPRINT ==========\n")
print(state.metadata["reasoning_fingerprint"])

# MEMORY UPDATE (once, after the debate)

print("\n\nSaving reasoning memory...\n")

result = memory_update_graph.invoke(state)
state = DebateState(**result)

print(
    f"Stored or updated "
    f"{state.metadata['stored_memory_count']} memories "
    f"for {state.metadata['user_id']}."
)
# ==========================================
# DEBATE FINISHED
# ==========================================

print(
    "\n\n========== DEBATE FINISHED ==========\n"
)

print(
    f"Total rounds: "
    f"{len(state.debate_history)}"
)


# ==========================================
# FULL TRANSCRIPT
# ==========================================

print(
    "\n========== TOOLS USED ==========\n"
)

for output in state.tool_outputs:

    print(
        f"Round {output.round_number} {output.agent}: "
        f"{output.tool_name}({output.arguments}) "
        f"{'ok' if output.ok else 'failed'} in {output.duration_ms} ms"
    )

print(
    "\n========== FULL TRANSCRIPT ==========\n"
)


for turn in state.debate_history:

    print(
        f"\nROUND {turn.round_number}"
    )

    print("-" * 50)

    print("\nUSER:")

    print(turn.user_argument)

    print("\nOPPONENT:")

    print(turn.opponent_argument)