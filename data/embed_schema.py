"""
Offline one-time script.
Reads table descriptions from app/schema/metadata.py,
embeds each one using OpenAI text-embedding-3-small,
and stores them in a local ChromaDB collection.

Run once (or after schema changes):
    uv run data/embed_schema.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
import chromadb
from openai import OpenAI

from app.schema.metadata import SCHEMA_METADATA

load_dotenv()

CHROMA_PATH = os.path.join(os.path.dirname(__file__), "..", "chroma_db")
COLLECTION_NAME = "schema_metadata"
EMBEDDING_MODEL = "text-embedding-3-small"


def build_document(table_name: str, meta: dict) -> str:
    """Combine table description and column descriptions into one embeddable string."""
    col_lines = "\n".join(
        f"  - {col}: {desc}" for col, desc in meta["columns"].items()
    )
    return (
        f"Table: {table_name}\n"
        f"Description: {meta['description']}\n"
        f"Columns:\n{col_lines}\n"
        f"SQL Schema: {meta['sql_schema']}"
    )


def main() -> None:
    client = OpenAI()
    chroma = chromadb.PersistentClient(path=CHROMA_PATH)

    # Delete and recreate collection for a clean embed on re-runs
    try:
        chroma.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = chroma.create_collection(COLLECTION_NAME)

    ids, documents, embeddings = [], [], []

    for table_name, meta in SCHEMA_METADATA.items():
        doc = build_document(table_name, meta)
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=doc)
        embedding = response.data[0].embedding

        ids.append(table_name)
        documents.append(doc)
        embeddings.append(embedding)
        print(f"  Embedded: {table_name}")

    collection.add(ids=ids, documents=documents, embeddings=embeddings)
    print(f"\nDone. {len(ids)} tables stored in ChromaDB at '{CHROMA_PATH}'.")


if __name__ == "__main__":
    main()
