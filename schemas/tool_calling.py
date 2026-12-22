"""
Provider-neutral tool-calling types.

Every provider converts to and from these, so a tool loop can switch
provider at any step (router fallback) without losing the conversation.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolSpec(BaseModel):
    """What the LLM is told about a tool."""

    name: str
    description: str
    # JSON schema of the arguments object.
    parameters: dict[str, Any]


class ToolCall(BaseModel):
    """One tool call requested by the LLM."""

    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    # Set when the provider sent arguments that are not valid JSON;
    # the executor reports it back to the model instead of crashing.
    arguments_error: str | None = None
    # Opaque per-provider data that must be echoed back, e.g. Gemini's
    # thought signature. Ignored by other providers.
    provider_data: dict[str, Any] = Field(default_factory=dict)


class ChatMessage(BaseModel):

    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    # assistant messages: the calls it made
    tool_calls: list[ToolCall] = Field(default_factory=list)
    # tool messages: which call this answers, and the tool's name
    tool_call_id: str | None = None
    name: str | None = None


class ToolResult(BaseModel):
    """What a tool returned for one call; kept in the debate state."""

    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: str
    ok: bool
    duration_ms: int = 0
    # Filled by the caller: which agent and round used the tool.
    agent: str | None = None
    round_number: int | None = None


class ToolResponse(BaseModel):
    """One LLM step: either tool calls, or final content."""

    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    provider_data: dict[str, Any] = Field(default_factory=dict)
