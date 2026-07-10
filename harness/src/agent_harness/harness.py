from collections.abc import Sequence
from dataclasses import dataclass

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.errors import GraphRecursionError


class StepBudgetExceeded(RuntimeError):
    """Raised when an agent does not finish within the configured step budget."""


@dataclass(frozen=True)
class HarnessConfig:
    system_prompt: str
    allowed_tools: tuple[str, ...] | None = None
    max_graph_steps: int = 12

    def __post_init__(self) -> None:
        if self.max_graph_steps < 2:
            raise ValueError("max_graph_steps must be at least 2")


@dataclass(frozen=True)
class ToolExecution:
    name: str
    arguments: dict[str, object]
    output: str | None
    status: str


@dataclass(frozen=True)
class HarnessResult:
    answer: str
    messages: tuple[BaseMessage, ...]
    tool_executions: tuple[ToolExecution, ...]
    model_calls: int

    def format_trace(self) -> str:
        if not self.tool_executions:
            return "No tools called."

        lines: list[str] = []
        for index, execution in enumerate(self.tool_executions, start=1):
            lines.append(
                f"{index}. {execution.name}({execution.arguments}) "
                f"[{execution.status}] -> {execution.output}"
            )
        return "\n".join(lines)


class AgentHarness:
    def __init__(
        self,
        model: BaseChatModel,
        tools: Sequence[BaseTool],
        config: HarnessConfig,
    ) -> None:
        tools_by_name = {tool.name: tool for tool in tools}
        allowed_names = config.allowed_tools or tuple(tools_by_name)
        unknown_names = set(allowed_names) - tools_by_name.keys()
        if unknown_names:
            names = ", ".join(sorted(unknown_names))
            raise ValueError(f"Unknown tools in allowlist: {names}")

        selected_tools = [tools_by_name[name] for name in allowed_names]
        self._config = config
        self._tool_names = tuple(tool.name for tool in selected_tools)
        self._agent = create_agent(
            model=model,
            tools=selected_tools,
            system_prompt=config.system_prompt,
            name="bootcamp-agent",
        )

    @property
    def tool_names(self) -> tuple[str, ...]:
        return self._tool_names

    def run(self, question: str) -> HarnessResult:
        normalized_question = question.strip()
        if not normalized_question:
            raise ValueError("question must not be empty")

        try:
            state = self._agent.invoke(
                {"messages": [{"role": "user", "content": normalized_question}]},
                config={
                    "recursion_limit": self._config.max_graph_steps,
                    "tags": ["agent-harness-demo"],
                },
            )
        except GraphRecursionError as error:
            raise StepBudgetExceeded(
                f"Agent exceeded the {self._config.max_graph_steps}-step budget"
            ) from error

        messages = tuple(state["messages"])
        final_message = messages[-1]
        if not isinstance(final_message, AIMessage):
            raise RuntimeError("Agent finished without an AI response")

        return HarnessResult(
            answer=_message_text(final_message),
            messages=messages,
            tool_executions=_extract_tool_executions(messages),
            model_calls=sum(isinstance(message, AIMessage) for message in messages),
        )


def _extract_tool_executions(messages: tuple[BaseMessage, ...]) -> tuple[ToolExecution, ...]:
    executions: list[ToolExecution] = []
    tool_messages = {
        message.tool_call_id: message
        for message in messages
        if isinstance(message, ToolMessage) and message.tool_call_id is not None
    }

    for message in messages:
        if not isinstance(message, AIMessage):
            continue
        for call in message.tool_calls:
            call_id = call.get("id")
            tool_message = tool_messages.get(call_id) if call_id is not None else None
            executions.append(
                ToolExecution(
                    name=call["name"],
                    arguments=dict(call["args"]),
                    output=_message_text(tool_message) if tool_message else None,
                    status=tool_message.status if tool_message else "missing",
                )
            )

    return tuple(executions)


def _message_text(message: BaseMessage) -> str:
    if isinstance(message.content, str):
        return message.content

    text_parts: list[str] = []
    for block in message.content:
        if isinstance(block, str):
            text_parts.append(block)
        elif block.get("type") == "text" and isinstance(block.get("text"), str):
            text_parts.append(block["text"])
    return "\n".join(text_parts)
