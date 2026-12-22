import time
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Type

from pydantic import BaseModel, ValidationError

from schemas.tool_calling import ToolCall, ToolResult, ToolSpec


def _strip_titles(schema):
    """Pydantic adds 'title' everywhere; the LLM doesn't need it."""

    if isinstance(schema, dict):
        return {
            key: _strip_titles(value)
            for key, value in schema.items()
            if key != "title"
        }

    if isinstance(schema, list):
        return [_strip_titles(item) for item in schema]

    return schema


class BaseTool(ABC):

    name: str
    description: str
    args_schema: Type[BaseModel]

    # Safety limits; subclasses may lower them.
    timeout_seconds: float = 20.0
    max_output_chars: int = 2500

    def spec(self) -> ToolSpec:

        return ToolSpec(
            name=self.name,
            description=self.description,
            parameters=_strip_titles(self.args_schema.model_json_schema()),
        )

    @abstractmethod
    def run(self, args: BaseModel) -> str:
        """Do the work. May raise; the registry turns errors into text."""


# Shared, so a hung tool can be abandoned without blocking the debate.
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="tool")


class ToolRegistry:
    """
    The tools one agent may use, and the only place tools are executed.

    Every call is validated, time-limited and size-limited, and never
    raises: failures come back as text so the LLM can recover.
    """

    def __init__(self, tools: list[BaseTool]):

        self._tools = {tool.name: tool for tool in tools}

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def specs(self) -> list[ToolSpec]:
        return [tool.spec() for tool in self._tools.values()]

    def execute(self, call: ToolCall) -> ToolResult:

        started = time.perf_counter()

        def result(text: str, ok: bool) -> ToolResult:

            return ToolResult(
                tool_call_id=call.id,
                tool_name=call.name,
                arguments=call.arguments,
                result=text,
                ok=ok,
                duration_ms=int((time.perf_counter() - started) * 1000),
            )

        tool = self._tools.get(call.name)

        if tool is None:
            return result(
                f"Error: unknown tool '{call.name}'. "
                f"Available tools: {', '.join(self.names)}.",
                False,
            )

        if call.arguments_error:
            return result(f"Error: {call.arguments_error}", False)

        try:
            args = tool.args_schema.model_validate(call.arguments)
        except ValidationError as error:
            problems = "; ".join(
                f"{'.'.join(str(p) for p in e['loc']) or 'arguments'}: {e['msg']}"
                for e in error.errors()
            )
            return result(f"Error: invalid arguments ({problems}).", False)

        future = _executor.submit(tool.run, args)

        try:
            output = future.result(timeout=tool.timeout_seconds)
        except FutureTimeout:
            return result(
                f"Error: {tool.name} timed out after "
                f"{tool.timeout_seconds:.0f}s.",
                False,
            )
        except Exception as error:
            return result(
                f"Error: {tool.name} failed ({type(error).__name__}: {error}).",
                False,
            )

        output = (output or "").strip() or "No results."

        if len(output) > tool.max_output_chars:
            output = output[: tool.max_output_chars] + "\n[truncated]"

        return result(output, True)
