# AI Coding Skills
> Five skills that turn "build me a feature" into a repeatable pipeline — align, specify, plan, build, review. Each one hands its output to the next.

---

## What's in Here

These are [Claude Code Skills](https://docs.claude.com/en/docs/claude-code/skills) — instruction files an agent reads before acting. Installed from [`mattpocock/skills`](https://github.com/mattpocock/skills), a public collection built around one idea: don't let an agent start coding until you've agreed on *what* to build, written that agreement down, broken it into small pieces, and checked the result against both your standards and the original ask.

You invoke **five** skills yourself. Two more are here because those five secretly depend on them — `grill-me` and `implement` are each barely a paragraph long; almost everything they do lives in the skill they delegate to.

```
  ai-coding-skills/
  ├── grill-me/       ←  you invoke this — interviews you until you agree on what to build
  ├── grilling/       ←  (dependency) the actual interview engine grill-me delegates to
  ├── to-spec/        ←  you invoke this — turns the agreed decisions into a written spec
  ├── to-tickets/     ←  you invoke this — slices the spec into small, ordered tickets
  ├── implement/      ←  you invoke this — builds one ticket, test-first
  ├── tdd/            ←  (dependency) the test-first discipline implement delegates to
  └── code-review/    ←  you invoke this — checks the result two ways: standards, and spec
```

Run them in order. Each one's only input is the previous one's output.

---

## [`grill-me/`](./grill-me/SKILL.md) — align on what you're building

> *You bring a rough idea. It interviews you until you both agree on what "done" means.*

You describe a feature — even vaguely. The skill maps every decision that idea implies as a tree, and interviews you branch by branch: what's in scope, what isn't, how failures should behave, what gets tested. For every question it also offers its own recommendation, so you can accept in a word or push back with an opinion.

**Invoke it:** `/grill-me <your rough description>`

**What to expect:** No code, no files — just a conversation. It looks up anything it can find by exploring your codebase (existing patterns, an existing glossary) rather than asking you; only genuine judgment calls get put to you. It refuses to move on until you confirm you've reached shared understanding. Everything settled here becomes the input to `/to-spec`.

---

## [`grilling/`](./grilling/SKILL.md) — the engine behind grill-me *(dependency)*

`grill-me`'s entire instruction is one line: "run a `/grilling` session." All the actual interviewing behaviour — mapping the decision tree, batching questions into rounds, always attaching a recommendation, waiting for facts to be found rather than asked — lives here. You never invoke this directly.

---

## [`to-spec/`](./to-spec/SKILL.md) — write the agreement down

> *Turns a conversation into a document a stranger could pick up.*

Takes everything decided during grilling (still in the same conversation — nothing here is read from disk) and writes it up as a spec: the problem, the solution, an extensive list of user stories, the implementation and testing decisions that were made, and what's explicitly out of scope. It does **not** ask you anything new — its whole job is synthesis, not interview.

**Invoke it:** `/to-spec` (no arguments — it works from conversation context)

**What to expect:** One markdown file, published to wherever your project tracks issues (a real tracker, or local markdown files). It will check with you that the seams it's chosen for testing feel right before finalizing. This spec is what `/to-tickets` reads next.

---

## [`to-tickets/`](./to-tickets/SKILL.md) — slice the spec into buildable pieces

> *Breaks one big spec into small tickets that each ship something real.*

Reads the spec and cuts it into **vertical slices** — each ticket is a thin but *complete* path through every layer (data, API, UI, tests), so it's independently demoable rather than "finish the whole database layer first." Each ticket also declares what blocks it, so you get a dependency graph, not just a list.

**Invoke it:** `/to-tickets` (reads the spec already in context, or a path you give it)

**What to expect:** It will **stop and show you the proposed breakdown before writing anything** — ticket titles, what each delivers, and the blocking relationships — and ask if the granularity and dependencies look right. Only after you approve does it publish one file per ticket, numbered in build order. These tickets are what `/implement` builds one at a time.

---

## [`implement/`](./implement/SKILL.md) — build one ticket, test-first

> *Five lines of instruction. Nearly all the discipline lives in the skill it calls.*

Takes exactly one ticket and builds it: writes the failing test first, then just enough code to pass it, running typecheck and the test suite as it goes. Once the ticket is done, it automatically runs `/code-review` on its own work before committing.

**Invoke it:** `/implement <path to one ticket>` — once per ticket, never for the whole backlog at once

**What to expect:** A real red-then-green cycle you can watch — a failing test appears before the code that satisfies it exists. Ends in a commit. Run it again for the next ticket.

---

## [`tdd/`](./tdd/SKILL.md) — the test-first discipline `implement` delegates to *(dependency)*

The actual rules for writing a test worth keeping: test observable behaviour, not internals; agree the "seam" you're testing at before writing anything; red before green, one small slice at a time. Comes with two reference docs (`tests.md`, `mocking.md`) on what a good test and a good mock look like. You never invoke this directly — `implement` reaches for it.

---

## [`code-review/`](./code-review/SKILL.md) — check the result, two ways

> *Two independent reviewers: does it follow your conventions, and does it do what was asked?*

Reviews the diff since a point you name (a commit, a branch) along **two separate axes**, run by two agents that never see each other's findings: **Standards** — does the code follow this repo's documented conventions, plus a baseline of common code-smell heuristics? — and **Spec** — does it actually implement what the originating ticket or spec asked, with nothing missing and nothing extra? The two reports are never merged into one score, because code can pass one axis and fail the other.

**Invoke it:** `/code-review since <commit-or-branch>`

**What to expect:** Two clearly separated reports. Findings can — and often do — survive even when every test passes and the build is clean; that's the point of having a second, independent check.

---

## The Full Loop

```
  grill-me    →  reach agreement on what to build
  to-spec     →  write that agreement down as a spec
  to-tickets  →  slice the spec into small, ordered tickets
  implement   →  build one ticket at a time, test-first
  code-review →  check each result against standards AND the spec
```

Findings from `code-review` that need real work don't get patched in place — they become new tickets, and the loop runs again.
