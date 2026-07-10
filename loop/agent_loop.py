"""
Loop Engineering for Agents
===========================
An LLM *agent* is, at its core, a **loop**:

    think  →  act (call a tool)  →  observe (read the result)  →  repeat

The model is stateless — it just maps messages to the next message. What
makes it feel *agentic* is the loop you wrap around it. "Loop engineering"
is the discipline of designing that loop well:

  * **A budget.**            Never let the loop run forever — cap iterations.
  * **A stop condition.**    Know when the agent is *done* (no more tool calls).
  * **Error recovery.**      A failed tool should feed the error back into the
                             loop, not crash the program. The model can then
                             retry or apologise.
  * **Observability.**       Record every step so you can see *why* the agent
                             did what it did.

This module hand-rolls that loop on top of LangChain primitives instead of
hiding it behind a one-line agent executor — because the whole point of the
bootcamp is to see the machinery.

The loop is model-agnostic: it works with any ``BaseChatModel`` that supports
tool calling (``ChatOpenAI`` in production, a scripted fake in the tests).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool

DEFAULT_SYSTEM_PROMPT = (
    "You are a concise financial assistant. Use the available tools to look up "
    "prices, convert currencies, and compute compound interest. Call one or more "
    "tools when they help, then give the user a short final answer. Do not invent "
    "numbers you can get from a tool."
)


# ---------------------------------------------------------------------------
# Observability: a record of what happened on every turn of the loop.
# ---------------------------------------------------------------------------


@dataclass
class ToolInvocation:
    """A single tool call the model requested, plus its outcome."""

    name: str
    args: dict
    result: str
    ok: bool


@dataclass
class LoopStep:
    """One iteration of the think → act → observe loop."""

    iteration: int
    thought: str  # the model's natural-language content this turn (may be empty)
    tool_invocations: list[ToolInvocation] = field(default_factory=list)


@dataclass
class LoopResult:
    """The outcome of running the loop to completion (or to its budget)."""

    output: str
    iterations: int
    stop_reason: str  # "final_answer" | "max_iterations"
    steps: list[LoopStep] = field(default_factory=list)
    messages: list[BaseMessage] = field(default_factory=list)

    @property
    def hit_budget(self) -> bool:
        return self.stop_reason == "max_iterations"


class AgentLoop:
    """A hand-rolled, observable ReAct-style agent loop.

    Parameters
    ----------
    model:
        Any tool-calling chat model (e.g. ``ChatOpenAI``).
    tools:
        The tools the model is allowed to call.
    system_prompt:
        Instructions prepended to every conversation.
    max_iterations:
        The loop budget. This is the single most important knob in loop
        engineering — it guarantees termination even if the model keeps
        asking for tools forever.
    on_step:
        Optional callback invoked with each :class:`LoopStep` as it happens,
        handy for streaming a trace to a UI or a log.
    """

    def __init__(
        self,
        model: BaseChatModel,
        tools: list[BaseTool],
        *,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        max_iterations: int = 6,
        on_step: Callable[[LoopStep], None] | None = None,
    ) -> None:
        if max_iterations < 1:
            raise ValueError("max_iterations must be at least 1.")
        self._tools_by_name = {t.name: t for t in tools}
        self._model = model.bind_tools(tools)
        self._system_prompt = system_prompt
        self._max_iterations = max_iterations
        self._on_step = on_step

    # -- tool execution -----------------------------------------------------

    def _run_tool(self, name: str, args: dict) -> ToolInvocation:
        """Execute a single tool, capturing failures instead of raising.

        Error recovery is a core piece of loop engineering: a bad tool call
        should become an *observation* the model can react to, not an
        exception that kills the run.
        """
        tool = self._tools_by_name.get(name)
        if tool is None:
            known = ", ".join(sorted(self._tools_by_name)) or "(none)"
            return ToolInvocation(
                name=name,
                args=args,
                result=f"Error: unknown tool {name!r}. Available tools: {known}.",
                ok=False,
            )
        try:
            result = tool.invoke(args)
            return ToolInvocation(name=name, args=args, result=str(result), ok=True)
        except Exception as exc:  # noqa: BLE001 - surface any tool failure to the model
            return ToolInvocation(
                name=name,
                args=args,
                result=f"Error: {type(exc).__name__}: {exc}",
                ok=False,
            )

    # -- the loop -----------------------------------------------------------

    def run(self, user_input: str) -> LoopResult:
        """Drive the agent loop until it produces a final answer or runs out
        of its iteration budget."""
        messages: list[BaseMessage] = [
            SystemMessage(content=self._system_prompt),
            HumanMessage(content=user_input),
        ]
        steps: list[LoopStep] = []

        for iteration in range(1, self._max_iterations + 1):
            ai_message = self._model.invoke(messages)
            assert isinstance(ai_message, AIMessage)
            messages.append(ai_message)

            thought = _as_text(ai_message.content)
            step = LoopStep(iteration=iteration, thought=thought)

            # STOP CONDITION: no tool calls means the model is done thinking.
            if not ai_message.tool_calls:
                steps.append(step)
                if self._on_step:
                    self._on_step(step)
                return LoopResult(
                    output=thought,
                    iterations=iteration,
                    stop_reason="final_answer",
                    steps=steps,
                    messages=messages,
                )

            # ACT + OBSERVE: run each requested tool and feed results back in.
            for call in ai_message.tool_calls:
                invocation = self._run_tool(call["name"], call["args"])
                step.tool_invocations.append(invocation)
                messages.append(
                    ToolMessage(
                        content=invocation.result,
                        tool_call_id=call["id"],
                    )
                )

            steps.append(step)
            if self._on_step:
                self._on_step(step)

        # BUDGET EXHAUSTED: return the best content we have rather than looping
        # forever. Guaranteeing termination is the whole reason the budget exists.
        last_text = next(
            (
                _as_text(m.content)
                for m in reversed(messages)
                if isinstance(m, AIMessage) and _as_text(m.content)
            ),
            "",
        )
        return LoopResult(
            output=last_text
            or "Stopped: reached the maximum number of reasoning steps without a final answer.",
            iterations=self._max_iterations,
            stop_reason="max_iterations",
            steps=steps,
            messages=messages,
        )


def _as_text(content: object) -> str:
    """Normalise message content (which may be a string or a list of blocks)
    into a plain string."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts).strip()
    return str(content).strip()
