"""
Tool calling in the OpenAI chat format, shared by Groq and NVIDIA
(both expose OpenAI-compatible chat completions).
"""

import json

from schemas.tool_calling import ChatMessage, ToolCall, ToolResponse, ToolSpec


def to_openai_messages(messages: list[ChatMessage]) -> list[dict]:

    converted = []

    for message in messages:

        if message.role == "tool":
            converted.append({
                "role": "tool",
                "tool_call_id": message.tool_call_id,
                "content": message.content or "",
            })
            continue

        item = {
            "role": message.role,
            "content": message.content or "",
        }

        if message.role == "assistant" and message.tool_calls:
            item["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": json.dumps(call.arguments),
                    },
                }
                for call in message.tool_calls
            ]

        converted.append(item)

    return converted


def to_openai_tools(tools: list[ToolSpec]) -> list[dict]:

    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }
        for tool in tools
    ]


def parse_arguments(raw) -> tuple[dict, str | None]:

    if isinstance(raw, dict):
        return raw, None

    if not raw:
        return {}, None

    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        return {}, f"Arguments were not valid JSON: {error}"

    if not isinstance(value, dict):
        return {}, "Arguments must be a JSON object."

    return value, None


def from_openai_message(message) -> ToolResponse:

    calls = []

    for index, call in enumerate(message.tool_calls or []):

        arguments, error = parse_arguments(call.function.arguments)

        calls.append(
            ToolCall(
                id=call.id or f"call_{index}",
                name=call.function.name,
                arguments=arguments,
                arguments_error=error,
            )
        )

    return ToolResponse(content=message.content, tool_calls=calls)


def recover_failed_tool_call(error) -> ToolResponse | None:
    """
    Groq validates tool calls server-side and rejects the whole response
    (400 tool_use_failed) when a call breaks the schema or names an
    unknown tool, but it returns the model's output as failed_generation.

    - gpt-oss sometimes wraps its final JSON answer as a call to a
      non-existent tool named "json": that is the answer, return it.
    - Any other call is returned as a normal tool call, so the tool
      registry answers with a precise error and the model can fix it.

    Returns None when nothing usable can be recovered.
    """

    body = getattr(error, "body", None)

    if not isinstance(body, dict):
        return None

    details = body.get("error", body)

    if not isinstance(details, dict) or details.get("code") != "tool_use_failed":
        return None

    raw = details.get("failed_generation")

    if not raw:
        return None

    try:
        generation = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None

    calls = generation if isinstance(generation, list) else [generation]

    if not all(isinstance(c, dict) and c.get("name") for c in calls):
        return None

    if len(calls) == 1 and calls[0]["name"] == "json":

        arguments = calls[0].get("arguments")

        content = (
            arguments
            if isinstance(arguments, str)
            else json.dumps(arguments)
        )

        return ToolResponse(content=content)

    tool_calls = []

    for index, call in enumerate(calls):

        arguments, arguments_error = parse_arguments(call.get("arguments"))

        tool_calls.append(
            ToolCall(
                id=f"recovered_{index}",
                name=call["name"],
                arguments=arguments,
                arguments_error=arguments_error,
            )
        )

    return ToolResponse(tool_calls=tool_calls)


def openai_generate_with_tools(
    client,
    model: str,
    messages: list[ChatMessage],
    tools: list[ToolSpec],
    **kwargs,
) -> ToolResponse:

    request = {
        "model": model,
        "messages": to_openai_messages(messages),
        **kwargs,
    }

    if tools:
        request["tools"] = to_openai_tools(tools)
        request["tool_choice"] = "auto"

    response = client.chat.completions.create(**request)

    return from_openai_message(response.choices[0].message)
