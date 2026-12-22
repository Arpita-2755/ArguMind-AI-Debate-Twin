from agents.base_agent import BaseAgent
from config.tools import OPPONENT_TOOLS_ENABLED
from services.opponent_service import OpponentService
from services.debate_service import DebateService
from tools import build_debate_tools


class OpponentAgent(BaseAgent):

    def __init__(self):
        super().__init__("Opponent")

    def run(self, state):

        current_turn = state.debate_history[-1]

        # Previous turns only.
        previous_history = state.debate_history[:-1]

        # Filled once by the memory graph before the debate starts.
        memory_context = state.metadata.get("memory_context")

        # Filled by the evidence graph just before this turn.
        evidence = state.retrieved_evidence

        # Filled by the fact-check graph for this round, if it ran.
        fact_check = state.metadata.get("fact_checks", {}).get(
            state.current_round
        )

        argument = None

        if OPPONENT_TOOLS_ENABLED and state.metadata.get(
            "opponent_tools_enabled", True
        ):
            try:
                result = OpponentService.generate_response_with_tools(
                    state.debate_plan,
                    current_turn.user_argument,
                    previous_history,
                    build_debate_tools(state.metadata),
                    memory_context,
                    evidence,
                    fact_check
                )

                for tool_result in result.tool_results:
                    tool_result.agent = self.name
                    tool_result.round_number = state.current_round

                state.tool_outputs.extend(result.tool_results)

                argument = result.content

            except Exception as error:
                # Tools are an extra; never lose the reply over them.
                print(f"Opponent tool loop failed, replying without tools: {error}")

        if not argument:
            argument = OpponentService.generate_response(
                state.debate_plan,
                current_turn.user_argument,
                previous_history,
                memory_context,
                evidence,
                fact_check
            )

        state = DebateService.complete_turn(
            state,
            argument
        )

        return state
