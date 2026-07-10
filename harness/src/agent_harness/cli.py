import argparse
import os

from langchain_openai import ChatOpenAI

from agent_harness.harness import AgentHarness, HarnessConfig
from agent_harness.tools import DEMO_TOOLS

SYSTEM_PROMPT = """
You are a concise financial education assistant.
Use the available tools when a question needs portfolio data or arithmetic.
Only discuss the synthetic demo data returned by the tools.
Do not present the response as personalized financial advice.
""".strip()


def build_harness() -> AgentHarness:
    model = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0,
    )
    return AgentHarness(
        model=model,
        tools=DEMO_TOOLS,
        config=HarnessConfig(
            system_prompt=SYSTEM_PROMPT,
            allowed_tools=("get_demo_portfolio", "calculate_management_fee"),
            max_graph_steps=12,
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the LangChain agent harness demo.")
    parser.add_argument(
        "question",
        nargs="?",
        default=("Look up demo-001 and calculate the annual fee if the management rate is 0.5%."),
    )
    args = parser.parse_args()

    result = build_harness().run(args.question)
    print(f"\nAnswer\n------\n{result.answer}")
    print(f"\nTrace\n-----\n{result.format_trace()}")
    print(f"\nModel calls: {result.model_calls}")


if __name__ == "__main__":
    main()
