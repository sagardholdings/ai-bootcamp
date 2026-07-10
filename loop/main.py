"""
Loop Engineering — Bootcamp Demo
================================
Run this to watch an agent loop think, call tools, and answer — with the
whole observe → think → act cycle printed out step by step.

Usage:
  export OPENAI_API_KEY=sk-...
  python main.py                        # runs a built-in sample question
  python main.py "How much is 500 GBP in JPY?"

The interesting code is in ``agent_loop.py`` (the loop) and ``tools.py``
(what the agent can do). This file just wires them to a real model and
prints the trace.
"""

from __future__ import annotations

import os
import sys

from agent_loop import AgentLoop, LoopResult, LoopStep
from tools import DEFAULT_TOOLS

SAMPLE_QUESTION = (
    "If I invest the current price of one AAPL share at 6% for 10 years, "
    "how much will it be worth in GBP?"
)


def print_step(step: LoopStep) -> None:
    print(f"\n─── iteration {step.iteration} ───")
    if step.thought:
        print(f"  thought: {step.thought}")
    for inv in step.tool_invocations:
        status = "ok" if inv.ok else "FAILED"
        print(f"  action : {inv.name}({inv.args})  [{status}]")
        print(f"  observe: {inv.result}")
    if not step.thought and not step.tool_invocations:
        print("  (no content)")


def print_summary(result: LoopResult) -> None:
    print("\n" + "=" * 60)
    print(f"  stop reason : {result.stop_reason}")
    print(f"  iterations  : {result.iterations}")
    if result.hit_budget:
        print("  NOTE: the loop hit its iteration budget before finishing.")
    print("=" * 60)
    print("\nFinal answer:\n  " + (result.output or "(empty)"))


def main() -> int:
    if not os.environ.get("OPENAI_API_KEY"):
        print("Please set OPENAI_API_KEY before running this demo.")
        return 1

    # Imported lazily so the module (and the tests) don't require the OpenAI
    # client just to be imported.
    from langchain_openai import ChatOpenAI

    question = " ".join(sys.argv[1:]).strip() or SAMPLE_QUESTION

    model = ChatOpenAI(model="gpt-4o", temperature=0)
    agent = AgentLoop(model, DEFAULT_TOOLS, max_iterations=6, on_step=print_step)

    print("=" * 60)
    print("  Loop Engineering — Bootcamp Demo")
    print("=" * 60)
    print(f"\nQuestion: {question}")

    result = agent.run(question)
    print_summary(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
