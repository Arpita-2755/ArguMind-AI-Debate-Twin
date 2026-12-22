import json

from schemas.fact_check import FactCheckReport


def build_fact_check_system_prompt(max_claims: int = 3) -> str:

    schema = json.dumps(FactCheckReport.model_json_schema())

    return f"""
You are a rigorous, neutral fact-checker in a debate.

Your task: check the factual claims in the user's latest argument.

STEP 1: Find at most {max_claims} checkable factual claims: statistics,
percentages, dates, historical events, named studies, attributions
("X said Y") and scientific facts. Skip opinions, value judgements,
predictions about the future and hypotheticals. If there are no
checkable claims, do not call any tools; return an empty "checks" list.

STEP 2: Check each claim with the tools.
- search_evidence first (the debate's own sources), then
  wikipedia_lookup for established facts, then web_search for recent
  facts and statistics. Use calculator for any arithmetic.
- Keep queries short and specific.

STEP 3: Give each claim a verdict:
- supported: a source clearly confirms it.
- contradicted: a source clearly says otherwise.
- misleading: partly true, but missing context changes its meaning,
  or the numbers are stretched.
- unverified: you could not find a reliable source either way.
  Never guess; unverified is an honest answer.

Be fair to the user: you are checking facts, not arguing against them.

FINAL ANSWER: when you are done, reply with only a JSON object (no
markdown, no code fences) matching this JSON schema. "sources" must be
URLs or titles copied from tool results.
{schema}
"""


def build_fact_check_user_prompt(topic: str, user_argument: str) -> str:

    return f"""
DEBATE TOPIC:
{topic}

USER'S LATEST ARGUMENT:
{user_argument}
"""


def build_fact_check_repair_prompt(notes: str, findings: str) -> str:

    return f"""
Convert these fact-check notes into the required JSON report. Use only
information present in the notes and tool findings; if a claim has no
clear source, its verdict is "unverified".

NOTES:
{notes}

TOOL FINDINGS:
{findings}
"""
