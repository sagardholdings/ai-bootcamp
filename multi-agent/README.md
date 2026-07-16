# Multi-Agent Workflows Demo
> Five orchestration patterns, one dispute, ~15 lines of harness.
> Run it, break it, learn it!

Built with **OpenAI** + plain Python — no agent framework required (with an optional **LangGraph** comparison at the end). Designed as a hands-on demo for engineers exploring how multi-agent systems are actually structured: the model never changes, only the shape of the work does.

---

## What Does It Do?

Most "multi-agent" explanations stay abstract. This demo doesn't.

It takes **one scenario** — Dana disputes a $124 charge in the EQ Bank app — and runs it through **five different team shapes**, printing real token counts and hand-offs at every step so you can see exactly what each agent's context looks like:

| # | Pattern | One line |
|---|---------|----------|
| 1 | **Chain** | agents in a line, short summaries between |
| 2 | **Orchestrator + workers** | a manager holds the story, workers get one instruction |
| 3 | **Router** | triage reads it, picks one lane |
| 4 | **Reflection** | the writer is never the approver |
| 5 | **Parallel** | a batch of isolated runs, merged at the end |

The punchline: it's the **same dispute and the same model every single time** — only the structure changes. The whole "framework" is one ~15-line `agent()` function.

---

## Architecture

```
  Baseline            one agent, four jobs, one big context

  1 · Chain           intake → evidence → decision → reply
                      (short summary passed at each hand-off)

  2 · Orchestrator    orchestrator plans (as JSON) → dispatches to a
                      worker registry → consolidates the results

  3 · Router          triage agent classifies each message →
                      exactly one specialist lane handles it

  4 · Reflection      drafter writes → critic reviews against a
                      checklist → approve, or back with reasons

  5 · Parallel        5 disputes fan out on a thread pool →
                      merge agent writes the shift handover
```

### File Overview

| File | What it does |
|------|-------------|
| `multi_agent_patterns_demo.ipynb` | The full walkthrough — baseline + all five patterns + wrap-up |
| `pyproject.toml` | Dependencies (managed by uv) |
| `.env.example` | Template for your API key — copy to `.env` |

### The Scenario

Dispute **#4821**: Dana reports a $124 charge at `NORTHSTAR*EQUIP TORONTO` that isn't hers. Two mocked bank systems (`fetch_card_records`, `get_policy`) stand in for real APIs — in production these would sit behind MCP tools (see the [`mcp/`](../mcp/README.md) demo). Mocking them keeps the run deterministic and safe.

---

## Setup

### Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/getting-started/installation/) — fast Python package manager
- An OpenAI API key → [platform.openai.com/api-keys](https://platform.openai.com/api-keys)

### 1 · Install uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2 · Create the environment and install dependencies

```bash
cd multi-agent
uv sync
```

That's it. `uv` reads `pyproject.toml`, creates `.venv`, and installs everything — including the optional LangGraph dependency for the last section.

### 3 · Set your OpenAI API key

```bash
cp .env.example .env
```

Then open `.env` and paste your real key:

```
OPENAI_API_KEY=sk-your-actual-key-here
```

The notebook loads it automatically via `python-dotenv` — no exporting required. `.env` is gitignored, so your key never leaves your machine.

---

## Running the Demo

```bash
uv run jupyter lab multi_agent_patterns_demo.ipynb
```

Run cells top to bottom. The notebook walks through:

1. The entire "framework" — an agent is just a system prompt + one job + a model call
2. **Baseline** — one agent doing all four jobs in one big context (note the input size!)
3. **Pattern 1 · Chain** — four agents in a line, watch the token counts stay small
4. **Pattern 2 · Orchestrator + workers** — the manager plans as JSON, delegates, consolidates
5. **Pattern 3 · Router** — three different messages, three different specialist lanes
6. **Pattern 4 · Reflection** — a deliberately naive first draft gets rejected by the critic, with reasons
7. **Pattern 5 · Parallel** — five disputes, one wall-clock, one merge agent
8. **Wrap-up** — total call/token counts, and the decision rule for picking a pattern
9. **Optional · LangGraph** — the front of the chain rebuilt as a graph, so you can see a framework is the same idea with state made explicit

**Watch three things as you run:** what each agent's context looks like (real token counts are printed), where the hand-offs happen, and what shows up in the logs.

A full run costs a few cents on `gpt-4o-mini`.

---

## Picking a Pattern — the Decision Rule

**Match the pattern to the shape of the work:**

| The work looks like... | Pick |
|---|---|
| a natural sequence | **Chain** |
| one goal, several sub-jobs | **Orchestrator + workers** |
| varied traffic, simple items | **Router** |
| quality matters more than latency | **Reflection** |
| many independent items | **Parallel** |

---

## Models Used

| Model | Used for |
|-------|---------|
| `gpt-4o-mini` | Every agent in every pattern (fastest + cheapest for a live demo) |
| `gpt-4o` | Optional swap in the config cell for smarter drafts |
