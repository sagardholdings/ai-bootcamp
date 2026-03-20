# LLM Memory Layer

> A custom long-term memory layer for LLMs — built from scratch, no paid services required.
> Run it, break it, learn from it.

Built with **DSPy** + **ChromaDB** + **OpenAI**. Designed as a hands-on demo for fintech engineers exploring how AI systems can remember users across sessions — just like a real financial advisor would.

---

## What Does It Do?

Every time you chat with an LLM, it starts with a blank slate. This project solves that.

It gives an LLM a **persistent memory layer** that:
- Remembers facts about a user across sessions
- Retrieves relevant memories before responding
- Automatically adds, updates, or deletes memories as conversations evolve
- Scopes all memories per user — so different users never see each other's data

The use case modelled here is a **personalised financial advisor** that builds a client profile over time.

---

## Architecture

```
User sends a message
        │
        ▼
┌─────────────────────────────────────────┐
│  Step 4 · response_generator.py         │
│  DSPy ReAct agent                       │
│  · Decides whether to search memory     │
│  · Generates a response                 │
│  · Flags if new info should be saved    │
└───────────────┬─────────────────────────┘
                │  save_memory = True?
                ▼
┌─────────────────────────────────────────┐
│  Step 3 · update_memory.py              │
│  DSPy ReAct agent                       │
│  · ADD    → store a new memory          │
│  · UPDATE → enrich an existing one      │
│  · DELETE → remove outdated info        │
│  · NOOP   → nothing to change           │
└───────────────┬─────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────┐
│  Step 1 · generate_embeddings.py        │
│  OpenAI text-embedding-3-large          │
│  · Converts text → 256-dim vectors      │
└───────────────┬─────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────┐
│  Step 2 · vectordb.py  →  ChromaDB      │
│  Local persistent store (no Docker)     │
│  · Insert / search / delete memories    │
│  · Scoped by user_id                    │
│  · Saved to ./chroma_db on disk         │
└─────────────────────────────────────────┘
```

### File Overview

| File | Step | What It Does |
|------|:----:|--------------|
| `mem/generate_embeddings.py` | 1 | Converts text → 256-dim vectors via OpenAI |
| `mem/vectordb.py` | 2 | All ChromaDB operations: insert, search, delete |
| `mem/update_memory.py` | 3 | ReAct agent: decides ADD / UPDATE / DELETE / NOOP |
| `mem/response_generator.py` | 4 | ReAct agent: retrieves memories, generates responses |
| `main.py` | — | Entry point: menu, onboarding, chat loop |

---

## Setup

### Prerequisites

- Python 3.10+
- An OpenAI API key → [get one here](https://platform.openai.com/api-keys)
- That's it. No Docker. No paid database. No external server.

### 1 · Create a virtual environment

```bash
cd "llm memory"
python3 -m venv venv
source venv/bin/activate        # Mac / Linux
# venv\Scripts\activate         # Windows
```

### 2 · Install dependencies

```bash
pip install -r requirements.txt
```

### 3 · Set your OpenAI API key

```bash
# Mac / Linux
export OPENAI_API_KEY="sk-..."

# Windows
$env:OPENAI_API_KEY = "sk-..."
```

### 4 · Run

```bash
python main.py
```

---

## Running the Script

```bash
python main.py          # runs as user_id = 1  (default)
python main.py 42       # runs as user_id = 42
```

The `user_id` argument scopes all memories to a specific user.
Different engineers in the bootcamp can each use their own ID and their memories will never mix.

On launch, you'll see this menu:

```
============================================================
  LLM Memory Layer — Bootcamp Demo
============================================================
  user_id = 1

[Step 2] Initialising vector store (ChromaDB)...

  What would you like to do?

  [1] Onboarding  — enter your details and save to ChromaDB
  [2] Chat        — start the memory-enabled chat loop
  [3] Both        — onboarding first, then chat
  [q] Quit

  Enter choice:
```

---

## Options

### Option 1 — Onboarding

```
Enter choice: 1
```

Walks you through 16 questions that a financial advisor would ask a new client.
Each answer is embedded (Step 1) and written directly to ChromaDB (Step 2).

```
────────────────────────────────────────────────────────────
  [Onboarding] Financial Advisor — Client Profile Setup
────────────────────────────────────────────────────────────
Please answer the questions below so your advisor can build
a personalised financial profile for you.
Leave any question blank to skip it.

  What is your full name?
  > Alex Johnson

  How old are you?
  > 34

  What is your current occupation or job title?
  > Senior Payments Engineer

  What company or organisation do you work for?
  > Monzo

  What is your approximate annual income?
  > £95k

  ...

  [Step 1] Generating embeddings for 16 memories...
  [Step 2] Writing to ChromaDB...

  Done. 16 memories stored for user_id=1.
  These will be retrieved automatically during the chat.
```

**Questions covered:**

| Category | Questions |
|----------|-----------|
| Identity | Full name, age |
| Employment | Job title, employer |
| Income | Annual income, additional income sources |
| Family | Marital status, children / dependents |
| Assets | Savings, existing investments |
| Liabilities | Outstanding debts |
| Risk profile | Attitude to financial risk |
| Goals | Short-term (1–2 yr), mid-term (3–5 yr), long-term (retirement) |
| Open-ended | Anything else to know |

> Any question can be skipped by pressing Enter with a blank answer.

---

### Option 2 — Chat

```
Enter choice: 2
```

Starts the memory-enabled chat loop immediately.
Use this on repeat visits — the agent already knows you from previous sessions.

```
[Step 4] Starting chat loop.
         Type a message. The agent will retrieve memories,
         generate a response, and update the store as needed.
         Press Ctrl+C to exit.

> What should I be doing about my retirement goal?

  [Step 1] Generating embedding for query: 'retirement goal financial planning'
  [Step 2] Searching vector store...

  [Retrieved Memories] 3 result(s) found:
    1. Long-term financial goals: retire at 50 (Categories: ['goals', 'long-term']) Relevance: 0.93
    2. Client holds ETFs and bonds (Categories: ['assets', 'investments']) Relevance: 0.81
    3. Risk attitude: balanced (Categories: ['risk-profile']) Relevance: 0.76

AI: Based on your goal to retire at 50 and your balanced risk profile,
    here's what I'd recommend focusing on right now...
```

Every response shows:
- Which query was embedded (Step 1)
- What was retrieved from ChromaDB (Step 2)
- The relevance score of each retrieved memory (0.0 → 1.0)

---

### Option 3 — Both (Recommended for first-time users)

```
Enter choice: 3
```

Runs **Onboarding** first, then immediately drops into the **Chat** loop.
The agent will already know everything about you before you type your first message.

```
  [Onboarding] Financial Advisor — Client Profile Setup
  ...
  Done. 16 memories stored for user_id=1.

[Step 4] Starting chat loop.

> What's the best way to reach my home ownership goal?

  [Retrieved Memories] 3 result(s) found:
    1. Mid-term financial goals: buy a home in 3 years (Categories: ['goals', 'mid-term']) Relevance: 0.94
    2. Emergency fund worth $50K (Categories: ['assets', 'financial-profile']) Relevance: 0.79
    3. No outstanding debts (Categories: ['liabilities', 'financial-profile']) Relevance: 0.71

AI: Great news — with no existing debt and a $50K emergency fund already in place,
    you're in a strong position to start saving for a deposit...
```

---

### Option q — Quit

```
Enter choice: q

Goodbye.
```

Exits cleanly. All memories are already persisted to `./chroma_db` on disk.

---

## How Memory Works

### Step 1 — Embedding
Every piece of text is converted to a **256-dimensional vector** using OpenAI's
`text-embedding-3-large` model. Vectors encode semantic meaning, so *"retire at 50"*
and *"early retirement planning"* will be close together in vector space even though
they use different words.

### Step 2 — Vector Store (ChromaDB)
Vectors are stored locally in `./chroma_db` alongside three metadata fields:

| Field | Example | Purpose |
|-------|---------|---------|
| `user_id` | `1` | Scopes memories per user |
| `categories` | `"goals,long-term"` | Labels for display and organisation |
| `date` | `"2026-03-19 20:09"` | Timestamp of when the memory was created |

Retrieval returns the **top 5** most semantically similar memories, filtered to
the current user, with a minimum relevance score of **0.1**.

### Step 3 — Memory Maintenance
After each turn where the user shares new information, the last 6 messages are
passed to a maintenance agent. It compares new information against existing
memories and picks one action:

| Action | When it fires |
|--------|--------------|
| `ADD` | Brand new fact not seen before |
| `UPDATE` | Existing memory needs enriching or correcting |
| `DELETE` | Old memory is now outdated |
| `NOOP` | Nothing has changed |

### Step 4 — Response Generation
The response agent follows the **ReAct pattern** (Reason → Act → Observe → Reason):

```
Thought:      The user asked about retirement. I should check my memory.
Action:       fetch_similar_memories("retirement planning")
Observation:  ["Retire at 50 · Relevance: 0.93", "Holds ETFs · Relevance: 0.81"]
Thought:      I have enough context. I'll generate a personalised response.
Response:     "Based on your goal to retire at 50..."
```

It also decides whether to write new memories — only doing so when the user
shared genuinely new information, avoiding redundant storage.

---

## Data Persistence

Memories survive between sessions automatically.

```
Session 1  →  Option 1 (Onboarding)  →  16 memories written to ./chroma_db
Session 2  →  Option 2 (Chat)        →  agent remembers everything from Session 1
Session 3  →  Option 2 (Chat)        →  new memories from Session 2 also available
```

To start fresh, delete the ChromaDB folder:

```bash
rm -rf chroma_db/
```

---

## Models Used

| Model | Used For |
|-------|---------|
| `gpt-4o` | Generating responses + memory maintenance decisions |
| `text-embedding-3-large` (256-dim) | Converting text to vectors for storage and search |

---

## Fintech Extensions to Explore

Once you're comfortable with the basics, here are some directions to take this further:

- **Transaction memory** — store facts like *"primary account is GBP current account"* to personalise product recommendations
- **Regulatory tagging** — label memories with `"kyc"`, `"aml"`, or `"psd2"` categories and filter searches by compliance domain
- **Multi-user isolation** — `user_id` is already in place; plug in your auth layer to scope memories per real customer
- **Graph memory** — swap ChromaDB for Neo4j and extract entity triplets like `Alex → goal → retire_at_50` for richer relational recall
- **Session summarisation** — compress long in-session transcripts into a rolling summary to reduce token usage

---

## Credits

Inspired by the [Mem0 architecture](https://github.com/mem0ai/mem0).
Original article: [How to Build Your Own Custom LLM Memory Layer from Scratch](https://towardsdatascience.com/how-to-build-your-own-custom-llm-memory-layer-from-scratch/)
Original source repo: [avbiswas/mem0-dspy](https://github.com/avbiswas/mem0-dspy)
