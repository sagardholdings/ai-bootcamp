# LangChain Agent Harness

> A small runtime around a LangChain agent that makes tool access, execution limits,
> observability, and testing explicit.

An **agent** decides what to do next. A **harness** controls the environment in which that
agent runs. The harness is the application code that selects tools, applies runtime limits,
records what happened, normalizes the result, and makes the whole system testable without
calling a live model.

This demo uses a synthetic portfolio lookup and a fee calculator. It is educational code,
not financial advice.

## Architecture

```text
User question
     |
     v
+---------------- AgentHarness ----------------+
| validate input                                |
| choose tools from an explicit allowlist       |
| create and invoke the LangChain agent         |
| enforce a graph-step budget                   |
| normalize the final answer                    |
| extract tool calls into an auditable trace    |
+---------------------+-------------------------+
                      |
             +--------+---------+
             |                  |
             v                  v
      ChatOpenAI model    Synthetic tools
                          - portfolio lookup
                          - fee calculation
```

## What the Harness Owns

| Concern | Implementation |
|---|---|
| Agent construction | LangChain `create_agent` |
| Dependency injection | Any LangChain `BaseChatModel` can be supplied |
| Tool policy | `allowed_tools` exposes only approved tools |
| Runaway-agent control | LangGraph recursion limit becomes a step budget |
| Observability | Every tool name, input, output, and status is returned |
| Stable application output | `HarnessResult` separates the answer from the raw messages |
| Testability | Tests use a scripted chat model; no API key or network is needed |

The important boundary is that tools do not decide whether they are available. The harness
selects the tools before the model sees them.

## File Overview

```text
harness/
├── src/agent_harness/
│   ├── harness.py    # reusable AgentHarness and result types
│   ├── tools.py      # deterministic demo tools
│   └── cli.py        # ChatOpenAI wiring and command-line interface
├── tests/
│   └── test_harness.py
├── pyproject.toml
└── README.md
```

## Setup

### Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- An OpenAI API key for the live CLI only

```bash
cd harness
uv sync --group dev
```

## Run the Live Demo

```bash
export OPENAI_API_KEY="sk-..."
uv run agent-harness-demo
```

The default question asks the agent to look up `demo-001` and calculate a 0.5% management
fee. Pass a different question as an argument:

```bash
uv run agent-harness-demo "What is the asset allocation for demo-002?"
```

Example output:

```text
Answer
------
The demo portfolio has 60% equities, 30% bonds, and 10% cash.

Trace
-----
1. get_demo_portfolio({'client_id': 'demo-001'}) [success] -> {...}

Model calls: 2
```

## Use the Harness in Code

```python
from langchain_openai import ChatOpenAI

from agent_harness import AgentHarness, HarnessConfig
from agent_harness.tools import DEMO_TOOLS

harness = AgentHarness(
    model=ChatOpenAI(model="gpt-4o-mini", temperature=0),
    tools=DEMO_TOOLS,
    config=HarnessConfig(
        system_prompt="Use tools for portfolio data and arithmetic.",
        allowed_tools=("get_demo_portfolio", "calculate_management_fee"),
        max_graph_steps=12,
    ),
)

result = harness.run("Calculate the 0.5% fee for demo-001.")
print(result.answer)
print(result.format_trace())
```

## Tests and Quality Checks

The tests cover direct answers, tool execution, traces, input validation, tool allowlisting,
deterministic tools, and the runaway-agent step budget.

```bash
uv run pytest
uv run ruff check .
uv run pyright
```

The scripted model in `tests/test_harness.py` returns predefined LangChain `AIMessage`
objects. This tests the real agent loop and tool execution without spending tokens or making
network requests.

## Production Extensions

This deliberately small harness can be extended at its existing boundaries:

- add a checkpointer for per-session conversation state
- replace the in-memory trace with OpenTelemetry or LangSmith callbacks
- add timeouts, token budgets, and model fallbacks
- add human approval before sensitive tools
- validate tool arguments and outputs against business policy
- persist run metadata for audit and replay

Keep these controls in the harness rather than relying on the model prompt to enforce them.
