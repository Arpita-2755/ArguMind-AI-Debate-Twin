from abc import ABC, abstractmethod

from schemas.tool_calling import ChatMessage, ToolResponse, ToolSpec


def flatten_messages(messages: list[ChatMessage]) -> str:
    """Render a tool conversation as one plain prompt."""

    parts = []

    for message in messages:

        if message.role == "tool":
            parts.append(
                f"[Result of tool {message.name}]\n{message.content}"
            )
            continue

        if message.content:
            parts.append(message.content)

        for call in message.tool_calls:
            parts.append(f"[Called tool {call.name} with {call.arguments}]")

    return "\n\n".join(parts)


class BaseLLMProvider(ABC):

    @abstractmethod
    def generate(self, prompt: str) -> str:
        pass

    @abstractmethod
    def generate_structured(self, prompt: str, schema):
        pass

    def generate_with_tools(
        self,
        messages: list[ChatMessage],
        tools: list[ToolSpec],
    ) -> ToolResponse:
        """
        Default for providers without native tool calling: answer
        without tools. Real providers override this.
        """

        return ToolResponse(content=self.generate(flatten_messages(messages)))
