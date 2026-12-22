from config.tools import OPPONENT_MAX_TOOL_CALLS
from prompts.opponent_prompt import build_opponent_prompt
from services.llm_service import LLMService
from services.tool_calling_service import ToolCallingService, ToolLoopResult
from tools.base import ToolRegistry


OPPONENT_TOOL_TASK = (
    "Write your reply to the user's current argument now. Call a tool "
    "first only if one specific fact would decide a point. Your final "
    "message is the reply itself, with no preamble."
)


class OpponentService:

    @staticmethod
    def generate_response(
        plan,
        user_argument,
        debate_history,
        memory_context=None,
        evidence=None,
        fact_check=None
    ):

        prompt = build_opponent_prompt(
            plan,
            user_argument,
            debate_history,
            memory_context,
            evidence,
            fact_check
        )

        return LLMService.generate(prompt)

    @staticmethod
    def generate_response_with_tools(
        plan,
        user_argument,
        debate_history,
        registry: ToolRegistry,
        memory_context=None,
        evidence=None,
        fact_check=None,
        max_tool_calls: int = OPPONENT_MAX_TOOL_CALLS
    ) -> ToolLoopResult:

        prompt = build_opponent_prompt(
            plan,
            user_argument,
            debate_history,
            memory_context,
            evidence,
            fact_check,
            tools_enabled=True
        )

        return ToolCallingService.run(
            prompt,
            OPPONENT_TOOL_TASK,
            registry,
            max_tool_calls=max_tool_calls,
        )
