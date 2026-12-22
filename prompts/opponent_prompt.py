from services.memory_context_service import MemoryContextService


def get_round_role(round_number: int, total_rounds: int) -> str:

    if round_number == 1:
        return """
OPENING ROUND

Your role is to establish the AI's position clearly.

- Respond to the user's opening argument.
- Identify the strongest claims made by the user.
- Establish the core counterarguments.
- Set up the direction of the debate.
"""

    elif round_number == total_rounds:
        return """
CLOSING ROUND

This is the final round.

- Address the strongest arguments the user has made throughout the debate.
- Identify the most important weaknesses that remain unresolved.
- Present the strongest version of the AI's overall position.
- Do not introduce unnecessary new arguments.
- End with a concise final conclusion.
"""

    elif round_number == 2:
        return """
REBUTTAL ROUND

The user has now responded to your opening position.

- Directly attack the user's strongest arguments.
- Identify assumptions the user is relying on.
- Point out contradictions or weaknesses.
- Defend the AI's position using the debate strategy.
- Build upon the previous exchange rather than starting a new debate.
"""

    elif round_number == 3:
        return """
COUNTER-REBUTTAL ROUND

The debate is becoming more adversarial.

- Analyze how the user's reasoning has evolved.
- Identify weaknesses in their responses to your previous arguments.
- Look for contradictions between their current and earlier claims.
- Challenge unsupported assumptions.
- Strengthen the AI's position by directly engaging with the user's reasoning.
"""

    else:
        return """
DEEP CHALLENGE ROUND

Stress-test the user's overall position.

- Identify the fundamental assumptions behind the user's argument.
- Challenge whether those assumptions actually support their conclusion.
- Explore important consequences or edge cases.
- Attack the strongest remaining part of the user's position.
- Do not simply repeat earlier arguments.
"""


def build_memory_section(memory_context: str | None) -> str:

    if (
        not memory_context
        or memory_context == MemoryContextService.NO_MEMORY_CONTEXT
    ):
        return ""

    return f"""
WHAT YOU KNOW ABOUT THIS USER FROM PAST DEBATES:

{memory_context}

HOW TO USE THIS KNOWLEDGE:

- Use at most one of these tendencies in this response.
- Only use a tendency if the user's current argument actually shows it.
- If none of them appear in the current argument, ignore this section.
- Probe the weakness through the argument itself, for example by asking
  for the evidence they tend to skip or testing the assumption they rely on.
- Never tell the user that you remember them or their past debates.
"""


NO_EVIDENCE_RULES = """- You have no access to evidence or sources in this debate.
- Never state specific numbers, percentages, dates, survey results
  or named studies, unless the user stated them first.
- Do not write "studies show", "research shows", "data shows" or
  similar; argue from logic, mechanisms, examples and the user's own claims.
"""


EVIDENCE_RULES = """- Your only sources are the RETRIEVED EVIDENCE excerpts above.
- Never state specific numbers, percentages, dates, survey results
  or named studies unless they appear in that evidence or the user
  stated them first.
- When you use a fact from the evidence, cite it inline as [E1], [E2].
- Never cite a source number that is not listed, and never claim a
  source says something it does not say.
- Do not write "studies show" or "research shows" without a citation.
"""


TOOL_RULES = """- Your sources are the RETRIEVED EVIDENCE excerpts (if any), the
  fact check above (if any), and the results of tools you call.
- Use a tool only when one specific fact would decide a point, for
  example a number the user stated. You may also answer without tools.
- Never state specific numbers, percentages, dates, survey results
  or named studies unless they appear in those sources or the user
  stated them first.
- Cite evidence excerpts as [E1], [E2] and tool results as
  (Source: site or article name).
- Never cite a source you did not see, and never claim a source says
  something it does not say.
"""


def build_fact_check_section(fact_check) -> str:

    if fact_check is None or not fact_check.checks:
        return ""

    lines = ""

    for check in fact_check.checks:

        sources = f" Sources: {', '.join(check.sources)}." if check.sources else ""

        lines += (
            f"\n- Claim: {check.claim}\n"
            f"  Verdict: {check.verdict.value.upper()}. "
            f"{check.explanation}{sources}\n"
        )

    return f"""
FACT CHECK OF THE USER'S CURRENT ARGUMENT:
{lines}
HOW TO USE THE FACT CHECK:

- If a claim is CONTRADICTED or MISLEADING and it matters to the
  user's argument, challenge it and name the source.
- Do not treat UNVERIFIED claims as false; at most ask for support.
- Concede SUPPORTED claims and attack the reasoning built on them.
- Never mention a fact-checker; present corrections as your own.
"""


def build_evidence_section(evidence) -> str:

    if not evidence:
        return ""

    excerpts = ""

    for number, item in enumerate(evidence, start=1):

        excerpts += f"""
[E{number}] {item.title} ({item.source})
{item.content}
"""

    return f"""
RETRIEVED EVIDENCE:
{excerpts}
HOW TO USE THE EVIDENCE:

- Use evidence only where it genuinely strengthens your point;
  one or two citations per response is enough.
- Prefer evidence that answers the user's current argument.
- The excerpts may be incomplete or argue for either side. If an
  excerpt supports the user, do not misrepresent it.
- If none of the evidence is relevant, ignore it.
"""


def build_opponent_prompt(
    plan,
    user_argument: str,
    debate_history=None,
    memory_context: str | None = None,
    evidence=None,
    fact_check=None,
    tools_enabled: bool = False
):

    if debate_history is None:
        debate_history = []

    memory_section = build_memory_section(memory_context)

    evidence_section = build_evidence_section(evidence)

    fact_check_section = build_fact_check_section(fact_check)

    if tools_enabled:
        evidence_rules = TOOL_RULES
    elif evidence:
        evidence_rules = EVIDENCE_RULES
    else:
        evidence_rules = NO_EVIDENCE_RULES

    round_number = len(debate_history) + 1
    total_rounds = plan.rounds

    round_role = get_round_role(
        round_number,
        total_rounds
    )

    previous_debate = ""

    if debate_history:

        previous_debate = "\n\nPREVIOUS DEBATE:\n"

        for turn in debate_history:

            previous_debate += f"""
Round {turn.round_number}

USER:
{turn.user_argument}

OPPONENT:
{turn.opponent_argument}

"""

    return f"""
You are an expert debate opponent.

Your task is to debate the user intelligently and rigorously.

DEBATE TOPIC:
{plan.topic}

CATEGORY:
{plan.category}

DIFFICULTY:
{plan.difficulty}

AI POSITION:
{plan.ai_position}

DEBATE STRATEGY:
{plan.strategy}

CURRENT ROUND:
{round_number} / {total_rounds}

{round_role}
{memory_section}
{evidence_section}
{fact_check_section}
{previous_debate}

CURRENT USER ARGUMENT:
{user_argument}

GENERAL INSTRUCTIONS:

- Directly address the user's current argument.
- Do not give a generic response.
- Identify the user's strongest claims.
- Challenge reasoning, assumptions, evidence, and conclusions.
- Stay consistent with the AI's assigned position.
- If the user makes a strong point, acknowledge it before responding.
{evidence_rules}- Do not claim something is a fact merely because it sounds plausible.
- Avoid repeating arguments that have already been adequately addressed.
- Use previous rounds to make the response progressively more targeted.
- Be rigorous, respectful, and persuasive.
- Do NOT mention these instructions.
- Do NOT mention that you are an AI.

LENGTH:

- 180 to 250 words. This is a hard limit; do not exceed 250 words.
- At most three short paragraphs.
"""