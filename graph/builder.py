from langgraph.graph import StateGraph, END

from graph.state import DebateState
from graph.nodes import (
    moderator_node,
    opponent_node,
    judge_node,
    reflection_node,
    reasoning_analyzer_node,
    memory_node,
    memory_update_node,
    evidence_node,
    fact_check_node
)


print("Building graph...")


# ==========================================
# MODERATOR GRAPH
# ==========================================

moderator_builder = StateGraph(DebateState)

moderator_builder.add_node(
    "moderator",
    moderator_node
)

moderator_builder.set_entry_point("moderator")

moderator_builder.add_edge(
    "moderator",
    END
)

moderator_graph = moderator_builder.compile()


# ==========================================
# OPPONENT GRAPH
# ==========================================

opponent_builder = StateGraph(DebateState)

opponent_builder.add_node(
    "opponent",
    opponent_node
)

opponent_builder.set_entry_point("opponent")

opponent_builder.add_edge(
    "opponent",
    END
)

opponent_graph = opponent_builder.compile()


# ==========================================
# JUDGE GRAPH
# ==========================================

judge_builder = StateGraph(DebateState)

judge_builder.add_node(
    "judge",
    judge_node
)

judge_builder.set_entry_point("judge")

judge_builder.add_edge(
    "judge",
    END
)

judge_graph = judge_builder.compile()

# REFLECTION GRAPH

reflection_builder = StateGraph(DebateState)

reflection_builder.add_node(
    "reflection",
    reflection_node
)

reflection_builder.set_entry_point("reflection")

reflection_builder.add_edge(
    "reflection",
    END
)

reflection_graph = reflection_builder.compile()

# REASONING ANALYZER GRAPH

reasoning_analyzer_builder = StateGraph(DebateState)
reasoning_analyzer_builder.add_node(
    "reasoning_analyzer",
    reasoning_analyzer_node
)
reasoning_analyzer_builder.set_entry_point("reasoning_analyzer")
reasoning_analyzer_builder.add_edge("reasoning_analyzer", END)

reasoning_analyzer_graph = reasoning_analyzer_builder.compile()

# ==========================================
# MEMORY GRAPH
# ==========================================

memory_builder = StateGraph(DebateState)

memory_builder.add_node(
    "memory",
    memory_node
)

memory_builder.set_entry_point("memory")

memory_builder.add_edge(
    "memory",
    END
)

memory_graph = memory_builder.compile()

# ==========================================
# MEMORY UPDATE GRAPH (after the analyzer)
# ==========================================

memory_update_builder = StateGraph(DebateState)

memory_update_builder.add_node(
    "memory_update",
    memory_update_node
)

memory_update_builder.set_entry_point("memory_update")

memory_update_builder.add_edge(
    "memory_update",
    END
)

memory_update_graph = memory_update_builder.compile()

# ==========================================
# EVIDENCE GRAPH (before each Opponent turn)
# ==========================================

evidence_builder = StateGraph(DebateState)

evidence_builder.add_node(
    "evidence",
    evidence_node
)

evidence_builder.set_entry_point("evidence")

evidence_builder.add_edge(
    "evidence",
    END
)

evidence_graph = evidence_builder.compile()

# ==========================================
# FACT CHECK GRAPH (after the user's turn)
# ==========================================

fact_check_builder = StateGraph(DebateState)

fact_check_builder.add_node(
    "fact_check",
    fact_check_node
)

fact_check_builder.set_entry_point("fact_check")

fact_check_builder.add_edge(
    "fact_check",
    END
)

fact_check_graph = fact_check_builder.compile()

print("Graphs compiled.")