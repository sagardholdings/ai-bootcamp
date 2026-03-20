"""
Step 4 — Response Generation with Memory Retrieval

A DSPy ReAct agent that:
  1. Optionally calls fetch_similar_memories (Steps 1+2) to retrieve context
  2. Generates a response using that context
  3. Sets save_memory=True when the user shares new information,
     which triggers the Step 3 maintenance agent
"""

from typing import Dict, List
import dspy
import asyncio

from mem.generate_embeddings import generate_embeddings
from mem.update_memory import update_memories
from mem.vectordb import get_all_categories, search_memories, stringify_retrieved_point

dspy.configure_cache(
    enable_disk_cache=False,
    enable_memory_cache=False,
)

model = dspy.LM(
    model="gpt-4o", temperature=1, max_tokens=16000
)


class ResponseGenerator(dspy.Signature):
    """
    You will be given a past conversation transcript between user and an AI agent, and
    the latest question by the user.

    You have the option to look up past memories from a vector database to fetch relevant
    context if required. You are also provided a list of existing categories in the memory
    database to quickly search across categories. Use an empty list to search across all.

    The retrieved information may or may not contain the information user wants.
    React accordingly.

    You must output the final response, and also decide if the latest interaction needs
    to be recorded into the memory database. New memories store new information the user provides.

    Only save memory if the new information is richer than what you retrieved or wasn't found.
    New memories should be made when the USER provides new info — not about the AI/assistant.
    """

    transcript: list[dict] = dspy.InputField()
    existing_categories: list[str] = dspy.InputField()
    question: str = dspy.InputField()
    response: str = dspy.OutputField()
    save_memory: bool = dspy.OutputField(
        description="True if a new memory record needs to be created for the latest interaction"
    )


async def run_chat(user_id):

    async def fetch_similar_memories(search_text: str, categories: list[str]):
        """
        Search memories from vector database if conversation requires additional context.

        Args:
            search_text: The string to embed and do vector similarity search
            categories: List of strings taken from existing_categories.
                        Use an empty list ([]) to search across all categories.
        """
        print(f"\n  [Step 1] Generating embedding for query: '{search_text}'")
        print(f"  [Step 2] Searching vector store (categories={categories or 'all'})...")
        search_vector = (await generate_embeddings([search_text]))[0]
        memories = await search_memories(
            search_vector,
            user_id=user_id,
            categories=None if len(categories) == 0 else categories,
        )
        memories_str = [stringify_retrieved_point(m) for m in memories]

        print(f"\n  [Retrieved Memories] {len(memories_str)} result(s) found:")
        if memories_str:
            for i, mem in enumerate(memories_str, 1):
                print(f"    {i}. {mem}")
        else:
            print("    (no matching memories found)")

        return {"memories": memories_str}

    response_generator = dspy.ReAct(
        ResponseGenerator, tools=[fetch_similar_memories], max_iters=2
    )
    past_messages = []
    existing_categories = await get_all_categories(user_id=user_id)

    print("Let's begin to chat! (Ctrl+C to exit)\n")

    while True:
        question = input("> ")

        with dspy.context(lm=model):
            out = await response_generator.acall(
                transcript=past_messages,
                question=question,
                existing_categories=existing_categories,
            )

        response = out.response

        past_messages.extend(
            [
                {"role": "user", "content": question},
                {"role": "assistant", "content": response},
            ]
        )

        if out.save_memory:
            print("\n  [Step 3] New information detected — running memory maintenance agent...")
            update_result = await update_memories(
                user_id=user_id,
                messages=past_messages[-6:],
            )
            print(f"  [Step 3] Done: {update_result}")
            existing_categories = await get_all_categories(user_id=user_id)
            print(f"  [Step 2] Known categories: {existing_categories}")

        print(f"\nAI: {response}\n")
