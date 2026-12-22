import os

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name: str, default: bool) -> bool:

    value = os.getenv(name)

    if value is None:
        return default

    return value.strip().lower() in ("1", "true", "yes", "on")


# Master switches (each can also be turned off per debate in metadata).
FACT_CHECK_ENABLED = _env_bool("FACT_CHECK_ENABLED", True)
OPPONENT_TOOLS_ENABLED = _env_bool("OPPONENT_TOOLS_ENABLED", True)
WEB_SEARCH_ENABLED = _env_bool("WEB_SEARCH_ENABLED", True)

# Budgets: each tool call costs one more LLM request on free tiers.
FACT_CHECK_MAX_TOOL_CALLS = 4
OPPONENT_MAX_TOOL_CALLS = 2

# Hard cap on LLM steps in one tool loop, whatever the model does.
MAX_TOOL_LOOP_STEPS = 5
