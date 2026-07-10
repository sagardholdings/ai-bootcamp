"""
Test fixtures for the loop-engineering demo
===========================================
The whole point of engineering the loop yourself is that it becomes
*testable* without a live LLM. Here we build a ``ScriptedChatModel`` — a
fake ``BaseChatModel`` that replays a predetermined sequence of assistant
turns. Each ``.invoke(...)`` returns the next scripted message, so a test
can describe exactly how the "model" behaves and then assert on how the
loop reacts.
"""

from __future__ import annotations

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class ScriptedChatModel(BaseChatModel):
    """A fake chat model that returns a fixed list of ``AIMessage``s in order.

    It records every call it receives so tests can assert on what the loop
    sent to the model. ``bind_tools`` is a no-op (the script already decides
    what "tool calls" come back).
    """

    responses: list[AIMessage]
    calls: list[list[BaseMessage]] = []
    cursor: int = 0

    def __init__(self, responses: list[AIMessage]) -> None:
        super().__init__(responses=list(responses), calls=[], cursor=0)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.calls.append(list(messages))
        if self.cursor >= len(self.responses):
            raise AssertionError(
                "ScriptedChatModel ran out of responses — the loop called the "
                "model more times than the script provided."
            )
        message = self.responses[self.cursor]
        self.cursor += 1
        return ChatResult(generations=[ChatGeneration(message=message)])

    def bind_tools(self, tools, **kwargs):  # noqa: ARG002 - fake ignores tools
        return self

    @property
    def _llm_type(self) -> str:
        return "scripted-chat-model"


def tool_call(name: str, args: dict, call_id: str) -> dict:
    """Build a LangChain tool-call dict for use inside an ``AIMessage``."""
    return {"name": name, "args": args, "id": call_id, "type": "tool_call"}


def ai_with_tools(tool_calls: list[dict], content: str = "") -> AIMessage:
    """An assistant turn that requests one or more tools."""
    return AIMessage(content=content, tool_calls=tool_calls)


def ai_final(content: str) -> AIMessage:
    """An assistant turn with no tool calls — i.e. a final answer."""
    return AIMessage(content=content)


@pytest.fixture
def scripted_model():
    """Factory fixture: pass a list of ``AIMessage``s, get a scripted model."""

    def _make(responses: list[AIMessage]) -> ScriptedChatModel:
        return ScriptedChatModel(responses)

    return _make
