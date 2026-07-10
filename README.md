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
  ├── memory/   ←  How does an LLM remember users across sessions?
  ├── mcp/      ←  How do you give an LLM secure, controlled access to data?
  └── loop/     ←  What actually turns a model into an agent?
```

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

## [`loop/`](./loop/README.md) — Loop Engineering for Agents

> *An LLM is stateless. The loop you wrap around it is what makes it an agent.*

A hand-rolled, observable agent loop in pure **LangChain** primitives — no `create_agent(...)` black box. The model thinks, the loop calls tools, feeds the results back, and repeats until the model is done or a budget stops it. Because the loop is model-agnostic, the whole thing is unit-tested offline with a scripted fake model — no API key required.

**What you'll explore:**
- The observe → think → act cycle that underpins every agent framework
- Iteration budgets that guarantee termination
- Stop conditions — knowing when the agent is actually done
- Tool-error recovery — turning a failed call into an observation instead of a crash
- Full-trace observability, and how to test an agent loop without a live LLM

→ **[Full walkthrough in loop/README.md](./loop/README.md)**

---

## The Bigger Picture

These demos are building blocks of the same thing:

```
  memory/   →  the LLM knows who you are and what you've told it before
  mcp/      →  the LLM can act on your behalf, with guardrails it can't circumvent
  loop/     →  the loop that ties thinking and acting together into an agent
```

Put them together and you have the foundation of a real agentic system — one that can hold context, take actions, and respect access boundaries across sessions and users.

---

## Prerequisites

- Python 3.10+
- An OpenAI API key → [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) for the `mcp/` demo
- `pip` for the `memory/` and `loop/` demos
