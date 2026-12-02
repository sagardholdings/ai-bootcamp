# Multi-Agent Workflows Demo
> Five orchestration patterns, one loan application, ~15 lines of harness.
> Run it, break it, learn it!

Built with **OpenAI** + plain Python — no agent framework required (with an optional **LangGraph** comparison at the end). Designed as a hands-on demo for engineers exploring how multi-agent systems are actually structured: the model never changes, only the shape of the work does.

---

## What Does It Do?

Most "multi-agent" explanations stay abstract. This demo doesn't.

It takes **one scenario** — a personal-loan application that needs a credit-worthiness memo — and runs it through **five different team shapes**, printing real token counts and hand-offs at every step so you can see exactly what each agent's context looks like:

| # | Pattern | One line |
|---|---------|----------|
| 1 | **Chain** | Gather → Assess → Memo, short summaries between |
| 2 | **Orchestrator + workers** | a manager holds the state, workers get one instruction |
| 3 | **Router** | triage reads it, picks one lane |
| 4 | **Reflection** | the writer is never the approver |
| 5 | **Parallel** | Monday's 30 deals as isolated runs, merged at the end |

The punchline: it's the **same application and the same model every single time** — only the structure changes. The whole "framework" is one ~15-line `agent()` function.

---

## Architecture

```
  Baseline            one agent, every job, one big context

  1 · Chain           gather → assess → memo
                      (short summary passed at each hand-off)

  2 · Orchestrator    orchestrator plans (as JSON) → dispatches to a
                      worker registry → consolidates the decision

  3 · Router          router agent classifies each new deal →
                      exactly one lane handles it (personal loan = the chain)

  4 · Reflection      memo agent drafts → critic reviews against a
                      checklist (policy cited? PII masked?) → approve,
                      or back with reasons

  5 · Parallel        30 deals fan out on a thread pool →
                      merge agent writes the Monday queue summary
```

### File Overview

| File | What it does |
|------|-------------|
| `multi_agent_patterns_demo.ipynb` | The full walkthrough — baseline + all five patterns + wrap-up |
| `pyproject.toml` | Dependencies (managed by uv) |
| `.env.example` | Template for your API key — copy to `.env` |

### The Scenario

Personal-loan application **LN-2041**: Jordan Reyes (fictional) asks for $25,000 over 60 months. Three jobs, three station agents — **Gather** (bureau + income docs), **Assess** (ratios + policy check), **Memo** (memo + recommendation). Mocked bank systems (`fetch_bureau_report`, `fetch_income_docs`, `get_policy`) stand in for real APIs — in production these would sit behind MCP tools (see the [`mcp/`](../mcp/README.md) demo). The ratios and Policy 3.1 pass/fail checks (`calc_ratios`) are plain Python: the model reads the verdicts and writes the judgement, it never does the arithmetic or number comparisons. Mocking keeps the run deterministic and safe. All names and data are fictional.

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
2. **Baseline** — one agent doing every job in one big context (note the input size!)
3. **Pattern 1 · Chain** — gather → assess → memo, watch the token counts stay small
4. **Pattern 2 · Orchestrator + workers** — the manager plans as JSON, delegates, consolidates
5. **Pattern 3 · Router** — three different deals, three different lanes (personal loan runs the chain)
6. **Pattern 4 · Reflection** — a deliberately naive first memo gets rejected by the critic, with reasons
7. **Pattern 5 · Parallel** — Monday's 30 deals, one wall-clock, one merge agent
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
