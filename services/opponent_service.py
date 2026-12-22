from services.llm_service import LLMService
from prompts.opponent_prompt import build_opponent_prompt


class OpponentService:

    @staticmethod
    def generate_response(
        plan,
        user_argument,
        debate_history,
        memory_context=None,
        evidence=None
    ):

        prompt = build_opponent_prompt(
            plan,
            user_argument,
            debate_history,
            memory_context,
            evidence
        )

        return LLMService.generate(prompt)
