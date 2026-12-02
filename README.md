# Sagard AI Bootcamp — The Agentic Shift
> Three hands-on demos that show how production AI systems are actually built, plus a skills library for building software the same way.
> No black boxes. No magic. Just code you can run, break, and learn from.

---

## What's in Here

Modern AI products are not just prompts. They're systems — with memory, tools, access control, and the ability to act on behalf of real users.

This repo contains three standalone demos that each tackle a different piece of that puzzle, plus a fourth folder that isn't a demo of an AI system but a set of skills for *building* one with Claude Code.

---

```
  ai-bootcamp/
  ├── memory/            ←  How does an LLM remember users across sessions?
  ├── mcp/               ←  How do you give an LLM secure, controlled access to data?
  ├── multi-agent/       ←  How do you structure many agents into one working system?
  └── ai-coding-skills/  ←  How do you get an AI coding agent to build the right thing?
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

## [`multi-agent/`](./multi-agent/README.md) — Multi-Agent Workflows Demo

> *One agent with a huge context works. Five small agents with the right structure work better.*

Five multi-agent orchestration patterns — **Chain**, **Orchestrator + workers**, **Router**, **Reflection**, and **Parallel** — each run against the *same* scenario (a personal-loan application that needs a credit-worthiness memo) so what you're comparing is the shape, not the task. Built with **OpenAI** and plain Python: the entire harness is one ~15-line `agent()` function, with an optional **LangGraph** version at the end.

**What you'll explore:**
- Why one-agent-does-everything works but doesn't scale (real token counts printed at every step)
- Hand-offs that pass short summaries instead of whole conversations
- An orchestrator that plans as JSON, delegates to a worker registry, and consolidates
- A critic agent that rejects drafts with reasons — the writer is never the approver
- Fanning out a batch on a thread pool and merging with a dedicated agent

→ **[Full walkthrough in multi-agent/README.md](./multi-agent/README.md)**

---

## [`ai-coding-skills/`](./ai-coding-skills/README.md) — AI-Native SDLC Skills

> *You bring a rough idea. Five skills turn it into aligned, tested, reviewed code — one small piece at a time.*

Five [Claude Code Skills](https://docs.claude.com/en/docs/claude-code/skills), vendored from [`mattpocock/skills`](https://github.com/mattpocock/skills), that chain into a repeatable pipeline: interview you until you agree on what to build, write that agreement down as a spec, slice the spec into small ordered tickets, build one ticket at a time test-first, then check the result two ways — against your conventions, and against the original ask. Each skill's only input is the previous one's output.

Unlike the other three folders, this isn't a demo you run — it's a reference you install into your own Claude Code project.

**What you'll explore:**
- `/grill-me` — a decision-tree interview that looks up facts itself and only asks you real judgment calls
- `/to-spec` → `/to-tickets` — turning a conversation into user stories, then into vertical, independently-shippable tickets
- `/implement` — genuine red-then-green test-first development, one ticket per run
- `/code-review` — two independent reviewers (standards vs. spec) that never merge their findings into one score
- Two skills you never invoke directly (`grilling`, `tdd`) that the pipeline skills quietly delegate to

→ **[Full walkthrough in ai-coding-skills/README.md](./ai-coding-skills/README.md)**

---

## The Bigger Picture

These three demos are building blocks of the same thing:

```
  memory/       →  the LLM knows who you are and what you've told it before
  mcp/          →  the LLM can act on your behalf, with guardrails it can't circumvent
  multi-agent/  →  many small agents, structured so the system stays legible and testable
```

Put them together and you have the foundation of a real agentic system — one that can hold context, take actions, respect access boundaries, and divide work across specialised agents.

`ai-coding-skills/` sits one level up from this diagram: it's not a piece of the *system* you're building, it's the *process* you use to build it — and any of it — correctly.

---

## Prerequisites

For `memory/`, `mcp/`, and `multi-agent/`:
- Python 3.10+
- An OpenAI API key → [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) for the `mcp/` and `multi-agent/` demos
- `pip` for the `memory/` demo

For `ai-coding-skills/`:
- [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) — no Python or OpenAI key needed
