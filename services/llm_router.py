import logging
import time
from typing import Callable, Type, TypeVar

from pydantic import BaseModel

from schemas.tool_calling import ChatMessage, ToolResponse, ToolSpec
from services.providers.base import BaseLLMProvider
from services.llm_errors import (
    LLMError,
    LLMAuthenticationError,
    LLMRateLimitError,
    LLMAccessError,
    LLMModelError,
    LLMConnectionError,
    LLMServerError,
    LLMResponseError,
)


T = TypeVar("T")

llm_log = logging.getLogger("argumind.llm")


class LLMRouter:

    FALLBACK_ERRORS = (
        LLMRateLimitError,
        LLMAccessError,
        LLMModelError,
        LLMConnectionError,
        LLMServerError,
        LLMResponseError,
    )

    def __init__(self, providers: list[BaseLLMProvider]):

        if not providers:
            raise ValueError(
                "LLMRouter requires at least one provider."
            )

        self.providers = providers

    def _route(self, call: Callable[[BaseLLMProvider], T]) -> T:
        """
        Try each provider in order. Temporary failures move on to the
        next provider; authentication errors and bugs are raised.
        """

        errors = []

        for provider in self.providers:

            provider_name = type(provider).__name__
            started = time.perf_counter()

            def log(outcome: str) -> None:
                llm_log.info(
                    "provider=%s outcome=%s duration_ms=%.0f",
                    provider_name,
                    outcome,
                    (time.perf_counter() - started) * 1000,
                )

            try:

                print(
                    f"[LLM Router] Trying {provider_name}..."
                )

                response = call(provider)

                log("ok")

                print(
                    f"[LLM Router] {provider_name} succeeded."
                )

                return response

            except self.FALLBACK_ERRORS as error:

                log(type(error).__name__)

                print(
                    f"[LLM Router] {provider_name} "
                    f"temporarily unavailable: {error}"
                )

                errors.append(
                    f"{provider_name}: {error}"
                )

                continue

            except LLMAuthenticationError:

                log("LLMAuthenticationError")

                print(
                    f"[LLM Router] {provider_name} "
                    f"authentication failed."
                )

                raise

            except LLMError:

                print(
                    f"[LLM Router] {provider_name} "
                    f"returned an unexpected LLM error."
                )

                raise

            except Exception:

                print(
                    f"[LLM Router] {provider_name} "
                    f"raised an unexpected error."
                )

                raise

        raise RuntimeError(
            "All LLM providers failed.\n"
            + "\n".join(errors)
        )

    def generate(self, prompt: str) -> str:

        return self._route(
            lambda provider: provider.generate(prompt)
        )

    def generate_structured(
        self,
        prompt: str,
        schema: Type[BaseModel]
    ):

        return self._route(
            lambda provider: provider.generate_structured(prompt, schema)
        )

    def generate_with_tools(
        self,
        messages: list[ChatMessage],
        tools: list[ToolSpec],
    ) -> ToolResponse:
        """
        One step of a tool conversation. Messages are provider-neutral,
        so each step can be served by a different provider.
        """

        return self._route(
            lambda provider: provider.generate_with_tools(messages, tools)
        )
