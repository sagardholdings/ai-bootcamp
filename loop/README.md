# Loop Engineering for Agents

> An LLM agent is just a **loop** wrapped around a stateless model.
> This demo hand-rolls that loop with **LangChain** so you can see — and test — every turn.

Built with **LangChain** + **OpenAI**. Designed as a hands-on demo for engineers who want to understand what an "agent" *actually is* underneath a framework's `create_agent(...)` one-liner.

---

## What Is "Loop Engineering"?

A language model is stateless. Given some messages, it returns the next message. That's it.

What makes a model feel *agentic* — able to look things up, do multi-step work, and act — is the **loop** you build around it:

```
        ┌──────────────────────────────────────┐
        │                                      │
        ▼                                      │
   ┌─────────┐    tool calls?    ┌──────────┐  │
   │  THINK  │ ────────yes─────▶ │   ACT    │  │
   │ (model) │                   │ (tools)  │  │
   └────┬────┘                   └────┬─────┘  │
        │ no tool calls               │        │
        ▼                             ▼        │
   ┌─────────┐                  ┌──────────┐   │
   │  DONE   │                  │ OBSERVE  │───┘
   │ (answer)│                  │ (results)│
   └─────────┘                  └──────────┘
```

**Loop engineering** is the discipline of designing that loop so it's *reliable*, not just clever. This demo shows four pillars:

| Pillar | Why it matters | Where in the code |
| --- | --- | --- |
| **Iteration budget** | An LLM can ask for tools forever. A hard cap guarantees the loop terminates. | `max_iterations` in `agent_loop.py` |
| **Stop condition** | You need to know when the agent is *done* — here, when it stops asking for tools. | `if not ai_message.tool_calls` |
| **Error recovery** | A failing tool should become an *observation* the model can react to, not a crash. | `AgentLoop._run_tool` |
| **Observability** | You must be able to see *why* the agent did what it did. | `LoopStep` / `on_step` trace |

---

## Why Hand-Roll the Loop?

LangChain (and every other framework) can hide this loop behind a single call. That's great for production — and terrible for *learning*, because the interesting decisions become invisible.

So here we build the loop ourselves on top of LangChain **primitives** (`ChatModel`, `@tool`, and the message types), keeping the framework's ergonomics while making the machinery explicit and unit-testable.

---

## Architecture

```
run(user_input)
      │
      ▼
┌─────────────────────────────────────────────┐
│  agent_loop.py  ·  AgentLoop.run()          │
│                                             │
│  messages = [System, Human]                 │
│  for iteration in 1..max_iterations:        │
│      ai = model.invoke(messages)   ← THINK  │
│      if not ai.tool_calls:  return  ← STOP  │
│      for call in ai.tool_calls:    ← ACT    │
│          result = run_tool(call)            │
│          messages.append(ToolMessage) ← OBSERVE
│  return "hit budget"               ← GUARD  │
└───────────────┬─────────────────────────────┘
                │  calls
                ▼
┌─────────────────────────────────────────────┐
│  tools.py  ·  @tool functions               │
│  · get_stock_price     (lookup)             │
│  · convert_currency    (FX)                 │
│  · compound_interest   (math)               │
└─────────────────────────────────────────────┘
```

Every run returns a `LoopResult`:

```python
LoopResult(
    output="AAPL is trading at $212.50 USD.",  # final answer
    iterations=2,                               # turns the loop took
    stop_reason="final_answer",                 # or "max_iterations"
    steps=[LoopStep(...), ...],                 # full think/act/observe trace
    messages=[SystemMessage, HumanMessage, ...] # raw transcript
)
```

---

## File Guide

| File | What it is |
| --- | --- |
| `agent_loop.py` | **The star.** The engineered loop — budget, stop condition, error recovery, tracing. |
| `tools.py` | Three simple, deterministic, financial-themed LangChain tools. |
| `main.py` | CLI entrypoint that wires the loop to `ChatOpenAI` and prints the trace. |
| `conftest.py` | A `ScriptedChatModel` fake — replays canned model turns so tests need no API key. |
| `test_agent_loop.py` | Tests for loop behaviour: tool use, error recovery, budget, tracing. |
| `test_tools.py` | Tests for the tools themselves. |

---

## Run It

### 1. Install

```bash
cd loop
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run the tests (no API key needed)

The loop is model-agnostic, so the tests drive it with a scripted fake model — they run offline and in milliseconds.

```bash
pytest -q
```

### 3. Run the live demo (needs an OpenAI key)

```bash
export OPENAI_API_KEY=sk-...
python main.py
# or ask your own question:
python main.py "How much is 500 GBP in JPY, and what's TSLA trading at?"
```

You'll see each iteration printed — the model's thought, the tool it called, the observation it got back — followed by a summary with the stop reason and iteration count.

---

## Things to Try (Break It, Learn From It)

- **Shrink the budget.** Set `max_iterations=1` in `main.py` and ask a multi-step question. Watch the loop hit its budget and report `stop_reason="max_iterations"`.
- **Ask for a bad ticker.** Try `python main.py "What's the price of FAKE?"` and watch the tool error flow back into the loop as an observation, so the model can recover.
- **Add a tool.** Drop a new `@tool` into `tools.py`, add it to `DEFAULT_TOOLS`, and the loop can use it immediately — no other changes required.
- **Add a reflection step.** After a final answer, feed it back and ask the model to critique itself before returning. (Hint: it's just another turn of the same loop.)

---

## The Bigger Picture

This is the same loop that powers every agent framework. Once you've built it by hand, `create_agent(...)`, `AgentExecutor`, and the rest stop being magic — you know exactly which knobs (budget, stop condition, error handling, observability) they're turning for you, and when to reach past them.
