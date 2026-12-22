"""
Tool calling: provider adapters, router, tool safety, tools, tool loop.

No network and no API quota: providers and search are fakes.
Run: python -m tests.test_tool_calling
"""

import base64
import json
import time
from types import SimpleNamespace

from google.genai import types
from pydantic import BaseModel

from schemas.tool_calling import ChatMessage, ToolCall, ToolResponse, ToolSpec
from services.llm_errors import LLMRateLimitError
from services.llm_router import LLMRouter
from services.llm_service import LLMService
from services.providers.base import BaseLLMProvider
from services.providers.gemini_provider import (
    PLACEHOLDER_SIGNATURE,
    GeminiProvider,
)
from services.providers.openai_tools import (
    from_openai_message,
    to_openai_messages,
    to_openai_tools,
)
from services.tool_calling_service import (
    BUDGET_EXHAUSTED,
    TOOL_SAFETY_RULES,
    ToolCallingService,
)
from tools import build_debate_tools
from tools.base import BaseTool, ToolRegistry
from tools.calculator import CalculatorError, CalculatorTool, calculate
from tools.web_search import WebSearchTool


# ========================================
# Fakes
# ========================================

class ScriptedProvider(BaseLLMProvider):
    """Returns the queued ToolResponses in order; records what it saw."""

    def __init__(self, steps, plain_reply="Plain fallback answer."):
        self.steps = list(steps)
        self.plain_reply = plain_reply
        self.seen = []
        self.plain_prompts = []

    def generate(self, prompt):
        self.plain_prompts.append(prompt)
        return self.plain_reply

    def generate_structured(self, prompt, schema):
        raise NotImplementedError

    def generate_with_tools(self, messages, tools):
        self.seen.append((list(messages), list(tools)))
        return self.steps.pop(0)


class RateLimitedProvider(BaseLLMProvider):

    def generate(self, prompt):
        raise LLMRateLimitError("busy")

    def generate_structured(self, prompt, schema):
        raise LLMRateLimitError("busy")

    def generate_with_tools(self, messages, tools):
        raise LLMRateLimitError("busy")


class PlainOnlyProvider(BaseLLMProvider):

    def generate(self, prompt):
        return f"plain:{len(prompt)}"

    def generate_structured(self, prompt, schema):
        raise NotImplementedError


class EchoArgs(BaseModel):
    text: str


class EchoTool(BaseTool):
    name = "echo"
    description = "Echo text."
    args_schema = EchoArgs

    def run(self, args):
        return args.text


class SlowTool(EchoTool):
    name = "slow"
    timeout_seconds = 0.2

    def run(self, args):
        time.sleep(1)
        return "too late"


class BrokenTool(EchoTool):
    name = "broken"

    def run(self, args):
        raise RuntimeError("disk on fire")


class ChattyTool(EchoTool):
    name = "chatty"
    max_output_chars = 50

    def run(self, args):
        return "x" * 500


def call(name, arguments=None, call_id="c1", **extra):
    return ToolCall(id=call_id, name=name, arguments=arguments or {}, **extra)


# ========================================
# OpenAI-format adapter (Groq, NVIDIA)
# ========================================

def test_openai_conversion():

    messages = [
        ChatMessage(role="system", content="sys"),
        ChatMessage(role="user", content="hi"),
        ChatMessage(
            role="assistant",
            content=None,
            tool_calls=[call("calculator", {"expression": "1+1"})],
        ),
        ChatMessage(role="tool", tool_call_id="c1", name="calculator", content="2"),
    ]

    converted = to_openai_messages(messages)

    assert [m["role"] for m in converted] == ["system", "user", "assistant", "tool"]
    assert converted[2]["tool_calls"][0]["function"] == {
        "name": "calculator",
        "arguments": '{"expression": "1+1"}',
    }
    assert converted[3] == {"role": "tool", "tool_call_id": "c1", "content": "2"}

    spec = ToolSpec(name="t", description="d", parameters={"type": "object"})
    assert to_openai_tools([spec])[0]["function"]["name"] == "t"

    def openai_call(arguments, call_id="x"):
        return SimpleNamespace(
            id=call_id,
            function=SimpleNamespace(name="calculator", arguments=arguments),
        )

    parsed = from_openai_message(
        SimpleNamespace(
            content=None,
            tool_calls=[openai_call('{"expression": "2*3"}'), openai_call("{bad")],
        )
    )

    assert parsed.tool_calls[0].arguments == {"expression": "2*3"}
    assert parsed.tool_calls[0].arguments_error is None
    assert parsed.tool_calls[1].arguments == {}
    assert "not valid JSON" in parsed.tool_calls[1].arguments_error

    text_only = from_openai_message(SimpleNamespace(content="done", tool_calls=None))
    assert text_only.content == "done" and text_only.tool_calls == []


# ========================================
# Gemini adapter
# ========================================

def test_gemini_conversion():

    signature = base64.b64encode(b"real-signature").decode()

    system, contents = GeminiProvider._to_contents([
        ChatMessage(role="system", content="sys"),
        ChatMessage(role="user", content="hi"),
        ChatMessage(
            role="assistant",
            tool_calls=[
                call("calculator", {"expression": "1+1"}, "a",
                     provider_data={"gemini_thought_signature": signature}),
                call("calculator", {"expression": "2+2"}, "b"),
            ],
        ),
        ChatMessage(role="tool", tool_call_id="a", name="calculator", content="2"),
    ])

    assert system == "sys"
    assert [c.role for c in contents] == ["user", "model", "user"]

    first, second = contents[1].parts
    assert first.function_call.args == {"expression": "1+1"}
    assert first.thought_signature == b"real-signature"
    # A call that came from another provider gets the placeholder.
    assert second.thought_signature == PLACEHOLDER_SIGNATURE

    response_part = contents[2].parts[0].function_response
    assert response_part.name == "calculator"
    assert response_part.response == {"result": "2"}

    fake_response = SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(
        role="model",
        parts=[
            types.Part(text="thinking...", thought=True),
            types.Part(text="Let me check."),
            types.Part(
                function_call=types.FunctionCall(
                    id="g1", name="web_search", args={"query": "x"}
                ),
                thought_signature=b"sig",
            ),
        ],
    ))])

    parsed = GeminiProvider._from_response(fake_response)

    assert parsed.content == "Let me check."
    assert parsed.tool_calls[0].name == "web_search"
    assert parsed.tool_calls[0].arguments == {"query": "x"}
    assert parsed.tool_calls[0].provider_data["gemini_thought_signature"] == (
        base64.b64encode(b"sig").decode()
    )


# ========================================
# Base default + router
# ========================================

def test_default_and_router_fallback():

    # A provider without native tools answers in plain text.
    reply = PlainOnlyProvider().generate_with_tools(
        [ChatMessage(role="user", content="hello")], []
    )
    assert reply.content.startswith("plain:") and reply.tool_calls == []

    scripted = ScriptedProvider([ToolResponse(content="from second")])

    router = LLMRouter([RateLimitedProvider(), scripted])

    reply = router.generate_with_tools([ChatMessage(role="user", content="q")], [])

    assert reply.content == "from second"


# ========================================
# Tool registry safety
# ========================================

def test_registry_safety():

    registry = ToolRegistry([EchoTool(), SlowTool(), BrokenTool(), ChattyTool()])

    spec = registry.specs()[0]
    assert spec.name == "echo"
    assert "title" not in str(spec.parameters)
    assert spec.parameters["required"] == ["text"]

    ok = registry.execute(call("echo", {"text": "hi"}))
    assert ok.ok and ok.result == "hi"

    unknown = registry.execute(call("rm_rf", {}))
    assert not unknown.ok and "unknown tool" in unknown.result

    bad_args = registry.execute(call("echo", {"wrong": 1}))
    assert not bad_args.ok and "invalid arguments" in bad_args.result

    bad_json = registry.execute(call("echo", arguments_error="Arguments were not valid JSON"))
    assert not bad_json.ok and "not valid JSON" in bad_json.result

    slow = registry.execute(call("slow", {"text": "x"}))
    assert not slow.ok and "timed out" in slow.result

    broken = registry.execute(call("broken", {"text": "x"}))
    assert not broken.ok and "disk on fire" in broken.result

    chatty = registry.execute(call("chatty", {"text": "x"}))
    assert chatty.ok and chatty.result.endswith("[truncated]")
    assert len(chatty.result) < 80


# ========================================
# Tools
# ========================================

def test_calculator():

    assert calculate("(120 - 80) / 80 * 100") == 50.0
    assert calculate("2 ** 10") == 1024
    assert calculate("sqrt(16) + max(1, 2)") == 6.0
    assert calculate("-3 % 2") == 1

    for dangerous in (
        "__import__('os').system('echo hi')",
        "().__class__",
        "open('x')",
        "9 ** 9 ** 9",
        "10 ** 200",
        "1 / 0",
        "'a' * 3",
        "x + 1",
        "True + 1",
    ):
        try:
            calculate(dangerous)
        except CalculatorError:
            continue
        raise AssertionError(f"Calculator accepted: {dangerous}")

    tool_result = ToolRegistry([CalculatorTool()]).execute(
        call("calculator", {"expression": "1/3"})
    )
    assert tool_result.ok and tool_result.result == "1/3 = 0.333333"

    error_result = ToolRegistry([CalculatorTool()]).execute(
        call("calculator", {"expression": "1/0"})
    )
    assert not error_result.ok and "Division by zero" in error_result.result


def test_web_search_formatting():

    class FakeSearch(WebSearchTool):
        def search(self, query, max_results):
            return [
                {"title": " AI and jobs ", "href": "https://example.org/a",
                 "body": "Engineers   remain in demand."},
            ][:max_results]

    result = ToolRegistry([FakeSearch()]).execute(
        call("web_search", {"query": "ai jobs"})
    )

    assert result.ok
    assert result.result == (
        "[1] AI and jobs\nURL: https://example.org/a\nEngineers remain in demand."
    )

    class CountingSearch(FakeSearch):
        asked = None
        def search(self, query, max_results):
            CountingSearch.asked = max_results
            return super().search(query, max_results)

    too_many = ToolRegistry([CountingSearch()]).execute(
        call("web_search", {"query": "ai", "max_results": 50})
    )
    assert too_many.ok and CountingSearch.asked == 5, "max_results is clamped"
    assert "maximum" not in str(WebSearchTool().spec().parameters)


def test_web_search_backend_chain():

    import ddgs

    tried = []

    class FakeDDGS:

        def __init__(self, timeout=None):
            pass

        def text(self, query, max_results, backend):
            tried.append(backend)
            if backend == "auto":
                raise RuntimeError("No results found.")
            if backend == "yahoo":
                return []
            return [{"title": "T", "href": "https://h", "body": "b"}]

    original = ddgs.DDGS
    ddgs.DDGS = FakeDDGS

    try:
        results = WebSearchTool().search("q", 3)
        assert tried == ["auto", "yahoo", "duckduckgo"]
        assert results[0]["href"] == "https://h"

        class DeadDDGS(FakeDDGS):
            def text(self, query, max_results, backend):
                raise RuntimeError("blocked")

        ddgs.DDGS = DeadDDGS

        result = ToolRegistry([WebSearchTool()]).execute(
            call("web_search", {"query": "ai jobs"})
        )
        assert not result.ok
        assert "use wikipedia_lookup" in result.result.lower()

    finally:
        ddgs.DDGS = original


def test_groq_failed_generation_recovery():

    from services.providers.openai_tools import recover_failed_tool_call

    def rejected(generation, code="tool_use_failed"):
        return SimpleNamespace(body={"error": {
            "code": code, "failed_generation": generation,
        }})

    final_answer = recover_failed_tool_call(rejected(
        '{"name": "json", "arguments": {"checks": [], "summary": "none"}}'
    ))
    assert final_answer.tool_calls == []
    assert json.loads(final_answer.content) == {"checks": [], "summary": "none"}

    bad_args = recover_failed_tool_call(rejected(
        '{"name": "web_search", "arguments": {"max_results": 10, "query": "x y"}}'
    ))
    assert bad_args.content is None
    assert bad_args.tool_calls[0].name == "web_search"
    assert bad_args.tool_calls[0].arguments == {"max_results": 10, "query": "x y"}

    unknown = recover_failed_tool_call(rejected(
        '{"name": "browser.search", "arguments": {"q": "x"}}'
    ))
    assert unknown.tool_calls[0].name == "browser.search"

    assert recover_failed_tool_call(rejected("not json")) is None
    assert recover_failed_tool_call(rejected("{}", code="other")) is None
    assert recover_failed_tool_call(SimpleNamespace(body=None)) is None
    assert recover_failed_tool_call(ValueError("x")) is None


def test_bad_generations_fall_back():

    import httpx
    from groq import BadRequestError
    from services.llm_errors import LLMResponseError
    from services.providers.groq_provider import GroqProvider

    response = httpx.Response(400, request=httpx.Request("POST", "https://x"))

    for code, expected in (
        ("output_parse_failed", LLMResponseError),
        ("tool_use_failed", LLMResponseError),
        ("context_length_exceeded", BadRequestError),
    ):
        error = BadRequestError(
            f"Error code: 400 - {{'error': {{'code': '{code}'}}}}",
            response=response,
            body={"error": {"code": code}},
        )

        assert type(GroqProvider._translate_error(error)) is expected, code

    # generate_structured used to leak raw Groq errors, so the router
    # re-raised a rate limit instead of falling back.
    from groq import RateLimitError
    from schemas.judge_result import JudgeResult
    from services.llm_errors import LLMRateLimitError

    def groq_with(create):
        provider = object.__new__(GroqProvider)  # no API key needed
        provider.client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create))
        )
        return provider

    def rate_limited(**kwargs):
        raise RateLimitError(
            "Rate limit reached",
            response=httpx.Response(429, request=httpx.Request("POST", "https://x")),
            body=None,
        )

    def bad_json(**kwargs):
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content="{not json"))])

    for create, expected in ((rate_limited, LLMRateLimitError), (bad_json, LLMResponseError)):
        try:
            groq_with(create).generate_structured("p", JudgeResult)
        except expected:
            continue
        raise AssertionError(f"Expected {expected.__name__}")


def test_debate_tool_set():

    names = build_debate_tools({}).names
    assert names == ["search_evidence", "web_search", "wikipedia_lookup", "calculator"]

    names = build_debate_tools({"web_search_enabled": False}).names
    assert "web_search" not in names


# ========================================
# Tool loop
# ========================================

def test_tool_loop_calls_tool_then_answers():

    provider = ScriptedProvider([
        ToolResponse(tool_calls=[call("calculator", {"expression": "6*7"})]),
        ToolResponse(content="The answer is 42."),
    ])

    LLMService.set_provider(provider)

    result = ToolCallingService.run(
        "You are helpful.",
        "What is 6*7?",
        ToolRegistry([CalculatorTool()]),
        max_tool_calls=3,
    )

    assert result.content == "The answer is 42."
    assert result.llm_steps == 2
    assert [r.result for r in result.tool_results] == ["6*7 = 42"]

    second_messages, tools = provider.seen[1]
    assert TOOL_SAFETY_RULES in second_messages[0].content
    assert second_messages[-1].role == "tool"
    assert second_messages[-1].tool_call_id == "c1"
    assert second_messages[-1].content == "6*7 = 42"
    assert tools[0].name == "calculator"


def test_tool_loop_budget_and_fallback():

    # The model asks for 3 calls with a budget of 1, then keeps calling.
    greedy = ToolResponse(tool_calls=[
        call("calculator", {"expression": "1+1"}, "a"),
        call("calculator", {"expression": "2+2"}, "b"),
        call("calculator", {"expression": "3+3"}, "c"),
    ])

    provider = ScriptedProvider([greedy] + [
        ToolResponse(tool_calls=[call("calculator", {"expression": "9"}, f"z{i}")])
        for i in range(5)
    ])

    LLMService.set_provider(provider)

    result = ToolCallingService.run(
        "sys", "q", ToolRegistry([CalculatorTool()]),
        max_tool_calls=1, max_steps=3,
    )

    # Only one tool really ran; the loop ended and fell back to plain text.
    assert len(result.tool_results) == 1
    assert result.content == "Plain fallback answer."
    assert result.llm_steps == 4

    messages, _ = provider.seen[1]
    answered = [m for m in messages if m.role == "tool"]
    assert [m.tool_call_id for m in answered] == ["a", "b", "c"]
    assert answered[1].content == BUDGET_EXHAUSTED
    assert "Do not call tools" in provider.plain_prompts[-1]


def test_tool_loop_empty_answer_falls_back():

    provider = ScriptedProvider([ToolResponse(content="   ")])

    LLMService.set_provider(provider)

    result = ToolCallingService.run(
        "sys", "q", ToolRegistry([CalculatorTool()]), max_tool_calls=2
    )

    assert result.content == "Plain fallback answer."


if __name__ == "__main__":

    print("=" * 50)
    print("     TOOL CALLING TESTS")
    print("=" * 50)

    test_openai_conversion()
    print("✅ OpenAI-format adapter (Groq, NVIDIA)")

    test_gemini_conversion()
    print("✅ Gemini adapter, thought signatures kept or placeholdered")

    test_default_and_router_fallback()
    test_groq_failed_generation_recovery()
    test_bad_generations_fall_back()
    print("✅ Plain-text default, router fallback, Groq rejected-call recovery")

    test_registry_safety()
    print("✅ Registry: unknown tool, bad args, timeout, crash, truncation")

    test_calculator()
    print("✅ Calculator is exact and rejects unsafe input")

    test_web_search_formatting()
    test_web_search_backend_chain()
    test_debate_tool_set()
    print("✅ Web search formatting, backend chain and debate tool set")

    test_tool_loop_calls_tool_then_answers()
    test_tool_loop_budget_and_fallback()
    test_tool_loop_empty_answer_falls_back()
    print("✅ Tool loop: results fed back, budget enforced, always answers")

    print("\n" + "=" * 50)
    print("✅ ALL TOOL CALLING TESTS PASSED")
    print("=" * 50)
