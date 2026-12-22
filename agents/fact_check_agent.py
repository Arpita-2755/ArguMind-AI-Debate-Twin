from agents.base_agent import BaseAgent
from config.tools import FACT_CHECK_ENABLED
from schemas.fact_check import FactCheckReport
from services.fact_check_service import FactCheckService
from tools import build_debate_tools


class FactCheckAgent(BaseAgent):
    """
    Runs after the user's turn, before the Opponent: checks the user's
    factual claims with tools and stores the report for this round in
    state.metadata["fact_checks"][round]. The Opponent and the Judge
    read it. A failure stores no report; the debate goes on.
    """

    def __init__(self):
        super().__init__("FactChecker")

    def run(self, state):

        metadata = state.metadata

        if not (FACT_CHECK_ENABLED and metadata.get("fact_check_enabled", True)):
            return state

        if not state.debate_history:
            return state

        round_number = state.current_round

        try:
            report, tool_results = FactCheckService.check(
                state.topic,
                state.debate_history[-1].user_argument,
                build_debate_tools(metadata),
            )
        except Exception as error:
            print(f"Fact check failed: {error}")
            return state

        for result in tool_results:
            result.agent = self.name
            result.round_number = round_number

        state.tool_outputs.extend(tool_results)

        reports: dict[int, FactCheckReport] = metadata.setdefault("fact_checks", {})
        reports[round_number] = report

        return state
