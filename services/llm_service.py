from typing import Type

from pydantic import BaseModel

from services.providers.base import BaseLLMProvider
from services.provider_factory import create_default_router
from services.llm_router import LLMRouter


def _build_default_router() -> LLMRouter | None:
    """
    None when no provider key is configured, so the app can be imported
    (for example in CI, where tests install a fake provider). The
    "No LLM providers are configured" error is raised on first use.
    """

    try:
        return create_default_router()
    except RuntimeError:
        return None


class LLMService:

    _router = _build_default_router()


    @classmethod
    def _get_router(cls) -> LLMRouter:

        if cls._router is None:
            cls._router = create_default_router()

        return cls._router


    @classmethod
    def set_provider(
        cls,
        provider: BaseLLMProvider
    ):
        """
        Set a single provider.

        Kept for backwards compatibility with
        existing tests and provider-specific testing.
        """

        cls._router = LLMRouter([
            provider
        ])


    @classmethod
    def set_router(
        cls,
        router: LLMRouter
    ):
        """
        Set the LLM router used by the application.
        """

        cls._router = router


    @classmethod
    def generate(
        cls,
        prompt: str
    ) -> str:

        return cls._get_router().generate(prompt)


    @classmethod
    def generate_structured(
        cls,
        prompt: str,
        schema: Type[BaseModel]
    ):

        return cls._get_router().generate_structured(
            prompt,
            schema
        )

    @classmethod
    def generate_with_tools(
        cls,
        messages,
        tools
    ):

        return cls._get_router().generate_with_tools(
            messages,
            tools
        )
