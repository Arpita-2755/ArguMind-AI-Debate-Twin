from config.tools import FACT_CHECK_MAX_TOOL_CALLS
from prompts.fact_check_prompt import (
    build_fact_check_repair_prompt,
    build_fact_check_system_prompt,
    build_fact_check_user_prompt,
)
from schemas.fact_check import FactCheckReport, Verdict
from schemas.tool_calling import ToolResult
from services.llm_errors import LLMResponseError
from services.llm_service import LLMService
from services.providers.structured_output import parse_structured
from services.tool_calling_service import ToolCallingService
from tools.base import ToolRegistry


class FactCheckService:

    @staticmethod
    def ground(
        report: FactCheckReport,
        tool_results: list[ToolResult],
    ) -> FactCheckReport:
        """
        Keep the report honest: a source must appear in a successful
        tool result, and a firm verdict needs at least one such source.
        """

        evidence_text = "\n".join(
            result.result for result in tool_results if result.ok
        ).lower()

        for check in report.checks:

            check.sources = [
                source
                for source in check.sources
                if source.strip() and source.strip().lower() in evidence_text
            ]

            if check.verdict != Verdict.UNVERIFIED and not check.sources:
                check.explanation = (
                    f"{check.explanation} (No tool source confirmed this, "
                    "so it is marked unverified.)"
                ).strip()
                check.verdict = Verdict.UNVERIFIED

        return report

    @classmethod
    def check(
        cls,
        topic: str,
        user_argument: str,
        registry: ToolRegistry,
        max_tool_calls: int = FACT_CHECK_MAX_TOOL_CALLS,
    ) -> tuple[FactCheckReport, list[ToolResult]]:

        loop = ToolCallingService.run(
            build_fact_check_system_prompt(),
            build_fact_check_user_prompt(topic, user_argument),
            registry,
            max_tool_calls=max_tool_calls,
        )

        try:
            report = parse_structured(loop.content, FactCheckReport, "Fact-checker")
        except LLMResponseError:
            # The final message wasn't clean JSON: one structured call
            # turns the notes and tool findings into the report.
            findings = "\n\n".join(
                f"{r.tool_name}({r.arguments}):\n{r.result}"
                for r in loop.tool_results
            ) or "(no tools were called)"

            report = LLMService.generate_structured(
                build_fact_check_repair_prompt(loop.content, findings),
                FactCheckReport,
            )

        return cls.ground(report, loop.tool_results), loop.tool_results
