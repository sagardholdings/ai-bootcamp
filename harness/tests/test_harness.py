from collections.abc import Sequence

import pytest
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agent_harness.harness import (
    AgentHarness,
    HarnessConfig,
    StepBudgetExceeded,
)
from agent_harness.tools import calculate_management_fee, get_demo_portfolio


class ScriptedChatModel(BaseChatModel):
    responses: list[AIMessage]
    response_index: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted-chat-model"

    def bind_tools(
        self,
        tools: Sequence[object],
        *,
        tool_choice: str | None = None,
        **kwargs: object,
    ) -> "ScriptedChatModel":
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: object,
    ) -> ChatResult:
        response = self.responses[self.response_index % len(self.responses)]
        self.response_index += 1
        return ChatResult(generations=[ChatGeneration(message=response)])


def make_harness(
    responses: list[AIMessage],
    *,
    allowed_tools: tuple[str, ...] | None = None,
    max_graph_steps: int = 12,
) -> AgentHarness:
    return AgentHarness(
        model=ScriptedChatModel(responses=responses),
        tools=(get_demo_portfolio, calculate_management_fee),
        config=HarnessConfig(
            system_prompt="Use tools when needed.",
            allowed_tools=allowed_tools,
            max_graph_steps=max_graph_steps,
        ),
    )


def test_returns_direct_model_response_without_tools() -> None:
    harness = make_harness([AIMessage(content="No tool is needed.")])

    result = harness.run("Say hello")

    assert result.answer == "No tool is needed."
    assert result.tool_executions == ()
    assert result.model_calls == 1


def test_executes_tool_and_builds_trace() -> None:
    harness = make_harness(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "calculate_management_fee",
                        "args": {"assets": 100_000, "fee_percent": 0.5},
                        "id": "fee-call",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="The annual fee is $500.00."),
        ]
    )

    result = harness.run("What is the annual fee?")

    assert result.answer == "The annual fee is $500.00."
    assert result.model_calls == 2
    assert len(result.tool_executions) == 1
    execution = result.tool_executions[0]
    assert execution.name == "calculate_management_fee"
    assert execution.arguments == {"assets": 100_000, "fee_percent": 0.5}
    assert execution.output == "$500.00"
    assert execution.status == "success"
    assert "calculate_management_fee" in result.format_trace()


def test_rejects_empty_questions() -> None:
    harness = make_harness([AIMessage(content="unused")])

    with pytest.raises(ValueError, match="question must not be empty"):
        harness.run("  ")


def test_rejects_unknown_tool_in_allowlist() -> None:
    with pytest.raises(ValueError, match="Unknown tools in allowlist: delete_everything"):
        make_harness(
            [AIMessage(content="unused")],
            allowed_tools=("delete_everything",),
        )


def test_exposes_only_allowlisted_tools() -> None:
    harness = make_harness(
        [AIMessage(content="done")],
        allowed_tools=("calculate_management_fee",),
    )

    assert harness.tool_names == ("calculate_management_fee",)


def test_stops_agents_that_exceed_the_step_budget() -> None:
    repeated_tool_call = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "get_demo_portfolio",
                "args": {"client_id": "demo-001"},
                "id": "repeated-call",
                "type": "tool_call",
            }
        ],
    )
    harness = make_harness([repeated_tool_call], max_graph_steps=2)

    with pytest.raises(StepBudgetExceeded, match="2-step budget"):
        harness.run("Keep looking up the portfolio forever")


def test_demo_tools_are_deterministic() -> None:
    portfolio = get_demo_portfolio.invoke({"client_id": "demo-001"})
    fee = calculate_management_fee.invoke({"assets": 250_000, "fee_percent": 0.5})

    assert '"owner": "Avery Chen"' in portfolio
    assert fee == "$1,250.00"
