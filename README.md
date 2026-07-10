# Sagard AI Bootcamp — The Agentic Shift
> Three hands-on demos that show how production AI systems are actually built.
> No black boxes. No magic. Just code you can run, break, and learn from.

---

## What's in Here

Modern AI products are not just prompts. They're systems — with memory, tools, access control, and the ability to act on behalf of real users.

This repo contains three standalone demos that each tackle a different piece of that puzzle.

---

```
  ai-bootcamp/
  ├── harness/  ←  How do you run an agent with limits, traces, and tests?
  ├── memory/   ←  How does an LLM remember users across sessions?
  └── mcp/      ←  How do you give an LLM secure, controlled access to data?
```

---

## [`harness/`](./harness/README.md) — LangChain Agent Harness

> *An agent chooses actions. The harness controls how those actions are allowed to run.*

A small, testable runtime built with **LangChain**. It constructs the agent, exposes only
allowlisted tools, enforces a step budget, and returns an auditable trace of every tool call.
The tests use a scripted chat model, so the complete agent loop can be verified without an
API key or network calls.

**What you'll explore:**
- Separating agent reasoning from runtime and policy controls
- Dependency-injecting models and tools
- Tool allowlists and runaway-agent step budgets
- Deterministic tests for model responses and tool calls

→ **[Full walkthrough in harness/README.md](./harness/README.md)**

---

## [`memory/`](./memory/README.md) — LLM Memory Layer

> *Every time you chat with an LLM, it starts with a blank slate. This fixes that.*

A persistent memory layer for LLMs — built from scratch using **DSPy** + **ChromaDB** + **OpenAI**. The LLM remembers facts about a user across sessions, updates those memories as new information comes in, and retrieves the right ones before generating a response.

Modelled as a **personalised financial advisor** that builds a client profile over time.

**What you'll explore:**
- Embedding text into vectors and storing them locally (no Docker, no paid database)
- Semantic retrieval — finding memories by meaning, not keyword
- A DSPy ReAct agent that decides whether to ADD, UPDATE, DELETE, or ignore a memory after each turn
- Multi-user isolation — different users, completely separate memory stores

→ **[Full walkthrough in memory/README.md](./memory/README.md)**

---

## [`mcp/`](./mcp/README.md) — Financial Advisors MCP Demo

> *The LLM calls tools on a server you control. You decide what it can see.*

A secure **Model Context Protocol** server in ~100 lines of Python — using **FastMCP** + **PyJWT** + **OpenAI**. Every tool call requires a cryptographically signed JWT. The server verifies it, extracts the role, and filters the response accordingly. The model cannot bypass the access control because the enforcement happens server-side, on every call.

Ships with a **Jupyter notebook** walkthrough and a **visual web UI** with a live AI copilot.

**What you'll explore:**
- The three MCP primitives — Tools, Resources, Prompts
- RS256 JWT verification on every tool call
- Role-based field filtering — same tool, different token, different data returned
- Consumer ownership enforcement via the JWT `sub` claim
- GPT-4o calling MCP tools automatically, with access denials handled gracefully

→ **[Full walkthrough in mcp/README.md](./mcp/README.md)**

---

## The Bigger Picture

These three demos are building blocks of the same thing:

```
  harness/  →  the agent runs inside explicit limits and produces an auditable trace
  memory/   →  the LLM knows who you are and what you've told it before
  mcp/      →  the LLM can act on your behalf, with guardrails it can't circumvent
```

Put them together and you have the foundation of a real agentic system — one that can hold context, take actions, and respect access boundaries across sessions and users.

---

## Prerequisites

- Python 3.10+
- An OpenAI API key → [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) for the `harness/` and `mcp/` demos
- `pip` for the `memory/` demo
