"""
Offline script — embed seed policy documents into ChromaDB.

Mirrors the schema-embedding flow but targets a separate 'policy_docs' collection.
Idempotent: the collection is dropped and recreated on each run.

Usage:
    uv run data/embed_policies.py
"""

import os
import sys

import chromadb

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core import llm
from app.policy.documents import SEED_POLICIES

CHROMA_PATH = os.path.join(os.path.dirname(__file__), "..", "chroma_db")
COLLECTION_NAME = "policy_docs"


def _embed(text: str) -> list[float]:
    client = llm.get_client()
    response = client.embeddings.create(model=llm.model_for("embedding"), input=text)
    return response.data[0].embedding


def main() -> None:
    chroma = chromadb.PersistentClient(path=CHROMA_PATH)

    # Idempotent: drop and recreate so re-runs reflect the current SEED_POLICIES.
    try:
        chroma.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = chroma.create_collection(COLLECTION_NAME)

    ids: list[str] = []
    documents: list[str] = []
    embeddings: list[list[float]] = []
    metadatas: list[dict] = []

    for doc in SEED_POLICIES:
        text = f"{doc['title']}\n\n{doc['text']}"
        ids.append(doc["id"])
        documents.append(text)
        embeddings.append(_embed(text))
        metadatas.append({"title": doc["title"]})

    collection.add(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    print(f"Embedded {len(ids)} policy documents into '{COLLECTION_NAME}'.")


if __name__ == "__main__":
    main()
