"""
LLM Memory Layer — Bootcamp Demo
=================================
Run this script to see all five steps of the memory pipeline in action:

  Step 1 — Embedding Generation    (mem/generate_embeddings.py)
  Step 2 — Vector Store            (mem/vectordb.py  →  ChromaDB)
  Step 3 — Memory Maintenance      (mem/update_memory.py)
  Step 4 — Response + Retrieval    (mem/response_generator.py)
  Step 5 — Entrypoint              (this file)

Usage:
  python main.py           # default user_id = 1
  python main.py 42        # custom user_id
"""

import asyncio
import sys
from datetime import datetime
from mem.vectordb import create_memory_collection, insert_memories, EmbeddedMemory
from mem.generate_embeddings import generate_embeddings
from mem.response_generator import run_chat


# ---------------------------------------------------------------------------
# Onboarding
# ---------------------------------------------------------------------------

ONBOARDING_QUESTIONS = [
    # Identity
    ("What is your full name?",
        ["identity"]),
    ("How old are you?",
        ["identity", "demographics"]),

    # Employment & income
    ("What is your current occupation or job title?",
        ["identity", "employment"]),
    ("What company or organisation do you work for?",
        ["identity", "employment"]),
    ("What is your approximate annual income (e.g. £40k–£60k, or a specific figure)?",
        ["income", "financial-profile"]),
    ("Do you have any additional sources of income, such as freelance work, rental income, or investments?",
        ["income", "financial-profile"]),

    # Family & dependents
    ("What is your marital status? (e.g. single, married, in a partnership)",
        ["personal", "family"]),
    ("Do you have any children or dependents? If so, how many and what are their ages?",
        ["personal", "family"]),

    # Assets, savings & liabilities
    ("Do you currently have any savings or an emergency fund? If so, roughly how much?",
        ["assets", "financial-profile"]),
    ("Do you hold any existing investments, such as stocks, ISAs, pension funds, or property?",
        ["assets", "investments"]),
    ("Do you have any outstanding debts or liabilities, such as a mortgage, student loan, or credit card debt?",
        ["liabilities", "financial-profile"]),

    # Risk profile
    ("How would you describe your attitude to financial risk? (e.g. conservative, balanced, or aggressive)",
        ["risk-profile"]),

    # Financial goals
    ("What are your short-term financial goals for the next 1–2 years? (e.g. build an emergency fund, pay off debt, save for a holiday)",
        ["goals", "short-term"]),
    ("What are your mid-term financial goals for the next 3–5 years? (e.g. buy a home, start a business, fund education)",
        ["goals", "mid-term"]),
    ("What are your long-term financial goals, such as retirement planning or building generational wealth?",
        ["goals", "long-term"]),

    # Open-ended
    ("Is there anything else you would like your financial advisor to know about your situation or priorities?",
        ["personal", "financial-profile"]),
]


async def run_onboarding(user_id: int):
    print("\n" + "─" * 60)
    print("  [Onboarding] Financial Advisor — Client Profile Setup")
    print("─" * 60)
    print("Please answer the questions below so your advisor can build")
    print("a personalised financial profile for you.")
    print("Your responses will be embedded and stored in ChromaDB.")
    print("Leave any question blank to skip it.\n")

    memories_to_store = []

    for question, categories in ONBOARDING_QUESTIONS:
        answer = input(f"  {question}\n  > ").strip()
        if not answer:
            continue

        # Compose a clean factoid from the Q&A pair
        memory_text = f"{question.rstrip('?')}: {answer}"
        memories_to_store.append((memory_text, categories))

    if not memories_to_store:
        print("\n  No details entered — skipping onboarding.\n")
        return

    print(f"\n  [Step 1] Generating embeddings for {len(memories_to_store)} memories...")
    texts = [m[0] for m in memories_to_store]
    embeddings = await generate_embeddings(texts)

    print("  [Step 2] Writing to ChromaDB...")
    await insert_memories([
        EmbeddedMemory(
            user_id=user_id,
            memory_text=text,
            categories=categories,
            date=datetime.now().strftime("%Y-%m-%d %H:%M"),
            embedding=embedding,
        )
        for (text, categories), embedding in zip(memories_to_store, embeddings)
    ])

    print(f"\n  Done. {len(memories_to_store)} memories stored for user_id={user_id}.")
    print("  These will be retrieved automatically during the chat.\n")


# ---------------------------------------------------------------------------
# Menu
# ---------------------------------------------------------------------------

def print_banner(user_id: int):
    print("=" * 60)
    print("  LLM Memory Layer — Bootcamp Demo")
    print("=" * 60)
    print(f"  user_id = {user_id}\n")


def print_menu():
    print("  What would you like to do?\n")
    print("  [1] Onboarding  — enter your details and save to ChromaDB")
    print("  [2] Chat        — start the memory-enabled chat loop")
    print("  [3] Both        — onboarding first, then chat")
    print("  [q] Quit\n")


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

async def main(user_id: int):
    print_banner(user_id)

    print("[Step 2] Initialising vector store (ChromaDB)...")
    await create_memory_collection()
    print()

    print_menu()
    choice = input("  Enter choice: ").strip().lower()

    if choice == "1":
        await run_onboarding(user_id)

    elif choice == "2":
        print("\n[Step 4] Starting chat loop.")
        print("         Type a message. The agent will retrieve memories,")
        print("         generate a response, and update the store as needed.")
        print("         Press Ctrl+C to exit.\n")
        await run_chat(user_id)

    elif choice == "3":
        await run_onboarding(user_id)
        print("[Step 4] Starting chat loop.")
        print("         Type a message. The agent will retrieve memories,")
        print("         generate a response, and update the store as needed.")
        print("         Press Ctrl+C to exit.\n")
        await run_chat(user_id)

    elif choice == "q":
        print("\nGoodbye.")
        sys.exit(0)

    else:
        print("\n  Invalid choice. Please run the script again and enter 1, 2, 3, or q.")
        sys.exit(1)


if __name__ == "__main__":
    user_id = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    try:
        asyncio.run(main(user_id))
    except KeyboardInterrupt:
        print("\n\nExiting. Memories persisted to ./chroma_db")
        sys.exit(0)
