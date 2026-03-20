"""
Step 2 — Vector Store (ChromaDB)

Handles all vector DB operations: collection setup, insert, semantic search,
delete, and category listing. Uses ChromaDB with a local persistent store —
no Docker or server required, just `pip install chromadb`.
"""

import asyncio
from datetime import datetime
from typing import Optional
from uuid import uuid4
from pydantic import BaseModel
import chromadb

# Persists to ./chroma_db — created automatically on first run
_chroma_client = chromadb.PersistentClient(path="./chroma_db")
COLLECTION_NAME = "memories"


# ---------------------------------------------------------------------------
# Data models (unchanged interface — only the backend swapped)
# ---------------------------------------------------------------------------

class EmbeddedMemory(BaseModel):
    user_id: int
    memory_text: str
    categories: list[str]
    date: str
    embedding: list[float]


class RetrievedMemory(BaseModel):
    point_id: str
    user_id: int
    memory_text: str
    categories: list[str]
    date: str
    score: float


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_collection():
    """Get or create the memories collection (cosine similarity)."""
    return _chroma_client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def _meta_to_retrieved(doc_id, document, metadata, distance) -> RetrievedMemory:
    score = 1.0 - distance  # cosine distance → similarity score
    categories = metadata.get("categories", "")
    return RetrievedMemory(
        point_id=doc_id,
        user_id=metadata["user_id"],
        memory_text=document,
        categories=categories.split(",") if categories else [],
        date=metadata.get("date", ""),
        score=round(score, 4),
    )


# ---------------------------------------------------------------------------
# Public async API
# ---------------------------------------------------------------------------

async def create_memory_collection():
    """Ensure the collection exists. Safe to call multiple times."""
    await asyncio.to_thread(_get_collection)
    print("[VectorDB] Collection ready (ChromaDB, local persistent store)")


async def insert_memories(memories: list[EmbeddedMemory]):
    """Upsert memories into the vector store."""
    def _insert():
        collection = _get_collection()
        collection.upsert(
            ids=[uuid4().hex for _ in memories],
            embeddings=[m.embedding for m in memories],
            documents=[m.memory_text for m in memories],
            metadatas=[
                {
                    "user_id": m.user_id,
                    # ChromaDB metadata must be scalar — store categories as CSV
                    "categories": ",".join(m.categories),
                    "date": m.date,
                }
                for m in memories
            ],
        )

    await asyncio.to_thread(_insert)


async def search_memories(
    search_vector: list[float],
    user_id: int,
    categories: Optional[list[str]] = None,
) -> list[RetrievedMemory]:
    """Return top-5 semantically similar memories for a user, filtered by user_id."""

    def _search():
        collection = _get_collection()
        total = collection.count()
        if total == 0:
            return []

        # Filter by user_id only — rely on vector similarity for relevance.
        # Note: ChromaDB 1.x $contains on string metadata is broken, so category
        # pre-filtering is skipped. Categories are retained as display metadata.
        where = {"user_id": {"$eq": user_id}}

        results = collection.query(
            query_embeddings=[search_vector],
            n_results=min(5, total),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        memories = []
        if results["ids"] and results["ids"][0]:
            for doc_id, document, metadata, distance in zip(
                results["ids"][0],
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ):
                score = 1.0 - distance
                if score >= 0.1:  # relevance threshold
                    memories.append(_meta_to_retrieved(doc_id, document, metadata, distance))
        return memories

    return await asyncio.to_thread(_search)


async def delete_user_records(user_id: int):
    """Delete all memories belonging to a user."""
    def _delete():
        collection = _get_collection()
        collection.delete(where={"user_id": {"$eq": user_id}})

    await asyncio.to_thread(_delete)


async def delete_records(point_ids: list[str]):
    """Delete specific memory records by their IDs."""
    def _delete():
        collection = _get_collection()
        collection.delete(ids=point_ids)

    await asyncio.to_thread(_delete)


async def fetch_all_user_records(user_id: int) -> list[RetrievedMemory]:
    """Retrieve all memories for a given user."""
    def _fetch():
        collection = _get_collection()
        results = collection.get(
            where={"user_id": {"$eq": user_id}},
            include=["documents", "metadatas"],
        )
        memories = []
        for doc_id, document, metadata in zip(
            results["ids"], results["documents"], results["metadatas"]
        ):
            memories.append(
                RetrievedMemory(
                    point_id=doc_id,
                    user_id=metadata["user_id"],
                    memory_text=document,
                    categories=metadata.get("categories", "").split(","),
                    date=metadata.get("date", ""),
                    score=1.0,
                )
            )
        return memories

    return await asyncio.to_thread(_fetch)


async def get_all_categories(user_id: int) -> list[str]:
    """Return all unique category tags for a user's memories."""
    def _fetch():
        collection = _get_collection()
        results = collection.get(
            where={"user_id": {"$eq": user_id}},
            include=["metadatas"],
        )
        seen = set()
        for metadata in results["metadatas"]:
            for cat in metadata.get("categories", "").split(","):
                cat = cat.strip()
                if cat:
                    seen.add(cat)
        return sorted(seen)

    return await asyncio.to_thread(_fetch)


def stringify_retrieved_point(retrieved_memory: RetrievedMemory) -> str:
    return (
        f"{retrieved_memory.memory_text} "
        f"(Categories: {retrieved_memory.categories}) "
        f"Relevance: {retrieved_memory.score:.2f}"
    )


if __name__ == "__main__":
    asyncio.run(create_memory_collection())
