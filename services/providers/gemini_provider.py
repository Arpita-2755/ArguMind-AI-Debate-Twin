import base64
from typing import Type

import httpx
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from config.llm import client, DEFAULT_MODEL
from services.providers.base import BaseLLMProvider
from schemas.tool_calling import (
    ChatMessage,
    ToolCall,
    ToolResponse,
    ToolSpec,
)
from services.providers.structured_output import (
    build_structured_prompt,
    parse_structured,
)
from services.llm_errors import (
    LLMAuthenticationError,
    LLMRateLimitError,
    LLMAccessError,
    LLMModelError,
    LLMConnectionError,
    LLMServerError,
    LLMResponseError,
)


# Gemini 3 rejects a replayed function call without its thought
# signature. Calls made by another provider (after a router fallback)
# have none, so they get this documented placeholder instead.
PLACEHOLDER_SIGNATURE = b"skip_thought_signature_validator"


class GeminiProvider(BaseLLMProvider):

    def __init__(self):

        self.client = client

    def generate(self, prompt: str) -> str:

        try:

            response = self.client.models.generate_content(
                model=DEFAULT_MODEL,
                contents=prompt
            )

            text = response.text

            if not text:
                raise LLMResponseError(
                    "Gemini returned an empty response."
                )

            return text

        except Exception as error:

            translated_error = self._translate_error(
                error
            )

            if translated_error is error:
                raise

            raise translated_error from error


    def generate_structured(
        self,
        prompt: str,
        schema: Type[BaseModel]
    ):

        try:

            response = self.client.models.generate_content(
                model=DEFAULT_MODEL,
                contents=build_structured_prompt(
                    prompt,
                    schema
                ),
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                )
            )

            return parse_structured(
                response.text,
                schema,
                "Gemini"
            )

        except Exception as error:

            translated_error = self._translate_error(
                error
            )

            if translated_error is error:
                raise

            raise translated_error from error

    @staticmethod
    def _to_contents(
        messages: list[ChatMessage],
    ) -> tuple[str | None, list[types.Content]]:

        system_parts = []
        contents = []

        for message in messages:

            if message.role == "system":
                if message.content:
                    system_parts.append(message.content)
                continue

            if message.role == "tool":
                contents.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part(
                                function_response=types.FunctionResponse(
                                    id=message.tool_call_id,
                                    name=message.name,
                                    response={"result": message.content or ""},
                                )
                            )
                        ],
                    )
                )
                continue

            if message.role == "user":
                contents.append(
                    types.Content(
                        role="user",
                        parts=[types.Part(text=message.content or "")],
                    )
                )
                continue

            # assistant
            parts = []

            if message.content:
                parts.append(types.Part(text=message.content))

            for call in message.tool_calls:

                signature = call.provider_data.get("gemini_thought_signature")

                parts.append(
                    types.Part(
                        function_call=types.FunctionCall(
                            id=call.id,
                            name=call.name,
                            args=call.arguments,
                        ),
                        thought_signature=(
                            base64.b64decode(signature)
                            if signature
                            else PLACEHOLDER_SIGNATURE
                        ),
                    )
                )

            if parts:
                contents.append(types.Content(role="model", parts=parts))

        system = "\n\n".join(system_parts) or None

        return system, contents

    @staticmethod
    def _from_response(response) -> ToolResponse:

        candidates = response.candidates or []

        if not candidates or not candidates[0].content:
            raise LLMResponseError("Gemini returned an empty response.")

        texts = []
        calls = []

        for index, part in enumerate(candidates[0].content.parts or []):

            if part.function_call is not None:

                provider_data = {}

                if part.thought_signature:
                    provider_data["gemini_thought_signature"] = (
                        base64.b64encode(part.thought_signature).decode()
                    )

                calls.append(
                    ToolCall(
                        id=part.function_call.id or f"call_{index}",
                        name=part.function_call.name,
                        arguments=dict(part.function_call.args or {}),
                        provider_data=provider_data,
                    )
                )

            elif part.text and not part.thought:
                texts.append(part.text)

        return ToolResponse(
            content="".join(texts) or None,
            tool_calls=calls,
        )

    def generate_with_tools(
        self,
        messages: list[ChatMessage],
        tools: list[ToolSpec],
    ) -> ToolResponse:

        try:

            system, contents = self._to_contents(messages)

            config = types.GenerateContentConfig(
                system_instruction=system,
                automatic_function_calling=(
                    types.AutomaticFunctionCallingConfig(disable=True)
                ),
            )

            if tools:
                config.tools = [
                    types.Tool(
                        function_declarations=[
                            types.FunctionDeclaration(
                                name=tool.name,
                                description=tool.description,
                                parameters_json_schema=tool.parameters,
                            )
                            for tool in tools
                        ]
                    )
                ]

            response = self.client.models.generate_content(
                model=DEFAULT_MODEL,
                contents=contents,
                config=config,
            )

            return self._from_response(response)

        except Exception as error:

            translated_error = self._translate_error(
                error
            )

            if translated_error is error:
                raise

            raise translated_error from error

    @staticmethod
    def _translate_error(error: Exception) -> Exception:

        if isinstance(error, genai_errors.APIError):

            code = error.code
            message = str(error)

            # Gemini reports a bad key as 400 INVALID_ARGUMENT.
            if code in (401, 403) or (
                code == 400 and "API key" in message
            ):
                return LLMAuthenticationError(
                    "Gemini authentication failed."
                )

            if code == 429:
                return LLMRateLimitError(
                    "Gemini rate limit or quota exceeded."
                )

            if code == 402:
                return LLMAccessError(
                    "Gemini access or billing restriction."
                )

            if code in (404, 410):
                return LLMModelError(
                    "Gemini model is unavailable."
                )

            if code >= 500:
                return LLMServerError(
                    "Gemini server error."
                )

        # Also covers httpx timeouts, which subclass it.
        if isinstance(error, httpx.TransportError):
            return LLMConnectionError(
                "Could not connect to Gemini or the request timed out."
            )

        return error
