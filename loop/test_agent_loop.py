"""
Tests for the engineered agent loop
===================================
These tests use the ``ScriptedChatModel`` fixture (see ``conftest.py``) so
they run offline, deterministically, and in milliseconds — no OpenAI key
required. Each test scripts the model's behaviour and asserts that the loop
does the right thing: calls tools, feeds results back, stops on a final
answer, recovers from errors, and respects its iteration budget.
"""

from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from agent_loop import AgentLoop
from conftest import ai_final, ai_with_tools, tool_call
from tools import DEFAULT_TOOLS


def test_single_tool_then_final_answer(scripted_model):
    model = scripted_model(
        [
            ai_with_tools([tool_call("get_stock_price", {"ticker": "AAPL"}, "c1")]),
            ai_final("AAPL is $212.50."),
        ]
    )
    agent = AgentLoop(model, DEFAULT_TOOLS)

    result = agent.run("What is AAPL trading at?")

    assert result.stop_reason == "final_answer"
    assert result.output == "AAPL is $212.50."
    assert result.iterations == 2
    assert not result.hit_budget

    # First step called the tool; the observation was captured.
    assert len(result.steps) == 2
    inv = result.steps[0].tool_invocations[0]
    assert inv.name == "get_stock_price"
    assert inv.ok
    assert "212.50" in inv.result


def test_tool_result_is_fed_back_to_model(scripted_model):
    """The observation must reach the model as a ToolMessage on the next turn."""
    model = scripted_model(
        [
            ai_with_tools([tool_call("get_stock_price", {"ticker": "MSFT"}, "c1")]),
            ai_final("done"),
        ]
    )
    agent = AgentLoop(model, DEFAULT_TOOLS)

    agent.run("price of MSFT?")

    # The second call to the model should include the ToolMessage observation.
    second_call_messages = model.calls[1]
    tool_messages = [m for m in second_call_messages if isinstance(m, ToolMessage)]
    assert len(tool_messages) == 1
    assert tool_messages[0].tool_call_id == "c1"
    assert "449.10" in tool_messages[0].content


def test_multiple_tool_calls_in_one_turn(scripted_model):
    model = scripted_model(
        [
            ai_with_tools(
                [
                    tool_call("get_stock_price", {"ticker": "AAPL"}, "c1"),
                    tool_call("get_stock_price", {"ticker": "TSLA"}, "c2"),
                ]
            ),
            ai_final("Here are both prices."),
        ]
    )
    agent = AgentLoop(model, DEFAULT_TOOLS)

    result = agent.run("prices of AAPL and TSLA?")

    assert len(result.steps[0].tool_invocations) == 2
    tool_messages = [m for m in model.calls[1] if isinstance(m, ToolMessage)]
    assert {m.tool_call_id for m in tool_messages} == {"c1", "c2"}


def test_immediate_final_answer_without_tools(scripted_model):
    model = scripted_model([ai_final("Hello, how can I help?")])
    agent = AgentLoop(model, DEFAULT_TOOLS)

    result = agent.run("hi")

    assert result.iterations == 1
    assert result.stop_reason == "final_answer"
    assert result.steps[0].tool_invocations == []


def test_tool_error_is_recovered_not_raised(scripted_model):
    """A failing tool becomes an observation; the loop keeps going."""
    model = scripted_model(
        [
            ai_with_tools([tool_call("get_stock_price", {"ticker": "NOPE"}, "c1")]),
            ai_final("Sorry, I couldn't find that ticker."),
        ]
    )
    agent = AgentLoop(model, DEFAULT_TOOLS)

    result = agent.run("price of NOPE?")

    inv = result.steps[0].tool_invocations[0]
    assert inv.ok is False
    assert "Unknown ticker" in inv.result
    # The error was fed back to the model as an observation.
    tool_messages = [m for m in model.calls[1] if isinstance(m, ToolMessage)]
    assert "Unknown ticker" in tool_messages[0].content
    assert result.stop_reason == "final_answer"


def test_unknown_tool_name_is_recovered(scripted_model):
    model = scripted_model(
        [
            ai_with_tools([tool_call("does_not_exist", {"x": 1}, "c1")]),
            ai_final("Let me try something else."),
        ]
    )
    agent = AgentLoop(model, DEFAULT_TOOLS)

    result = agent.run("do the thing")

    inv = result.steps[0].tool_invocations[0]
    assert inv.ok is False
    assert "unknown tool" in inv.result.lower()


def test_max_iterations_budget_is_enforced(scripted_model):
    """If the model never stops asking for tools, the budget must stop it."""
    looping = [
        ai_with_tools([tool_call("get_stock_price", {"ticker": "AAPL"}, f"c{i}")])
        for i in range(10)
    ]
    model = scripted_model(looping)
    agent = AgentLoop(model, DEFAULT_TOOLS, max_iterations=3)

    result = agent.run("loop forever")

    assert result.stop_reason == "max_iterations"
    assert result.hit_budget
    assert result.iterations == 3
    # The model was invoked exactly budget-many times.
    assert len(model.calls) == 3


def test_on_step_callback_receives_every_step(scripted_model):
    model = scripted_model(
        [
            ai_with_tools([tool_call("get_stock_price", {"ticker": "AAPL"}, "c1")]),
            ai_final("done"),
        ]
    )
    seen = []
    agent = AgentLoop(model, DEFAULT_TOOLS, on_step=seen.append)

    agent.run("price?")

    assert [s.iteration for s in seen] == [1, 2]


def test_system_prompt_is_first_message(scripted_model):
    model = scripted_model([ai_final("ok")])
    agent = AgentLoop(model, DEFAULT_TOOLS, system_prompt="be terse")

    agent.run("hey")

    first_call = model.calls[0]
    assert isinstance(first_call[0], SystemMessage)
    assert first_call[0].content == "be terse"
    assert isinstance(first_call[1], HumanMessage)
    assert first_call[1].content == "hey"


def test_messages_transcript_is_returned(scripted_model):
    model = scripted_model(
        [
            ai_with_tools([tool_call("get_stock_price", {"ticker": "AAPL"}, "c1")]),
            ai_final("AAPL is $212.50."),
        ]
    )
    agent = AgentLoop(model, DEFAULT_TOOLS)

    result = agent.run("price?")

    types = [type(m) for m in result.messages]
    assert types == [SystemMessage, HumanMessage, AIMessage, ToolMessage, AIMessage]


def test_invalid_max_iterations_rejected(scripted_model):
    model = scripted_model([ai_final("x")])
    with pytest.raises(ValueError):
        AgentLoop(model, DEFAULT_TOOLS, max_iterations=0)
