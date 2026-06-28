"""
Schema retriever — used at query time.

Takes a user's natural language question, embeds it, queries ChromaDB,
and returns the top-k most relevant table schemas as a formatted string
ready to inject into the LLM system prompt.

Usage:
    from app.pipeline.schema_retriever import retrieve_relevant_schema
    schema_context = retrieve_relevant_schema("total orders placed last month")
"""

import os
import chromadb

from app.core import llm

CHROMA_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "chroma_db")
COLLECTION_NAME = "schema_metadata"

# Adaptive retrieval (Option B): return every table whose similarity distance is
# within DISTANCE_THRESHOLD of the closest match, capped at MAX_TABLES.
# This lets simple queries get 2-3 tables and complex multi-table queries get more,
# instead of a fixed top-k that silently drops needed tables.
MAX_TABLES = 6  # hard cap — never expose more than this many tables
MIN_TABLES = 2  # always return at least this many (best matches)
DISTANCE_THRESHOLD = 0.5  # include tables within this cosine distance of the best match

_collection: chromadb.Collection | None = None


def _get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        chroma = chromadb.PersistentClient(path=CHROMA_PATH)
        _collection = chroma.get_collection(COLLECTION_NAME)
    return _collection


def retrieve_relevant_schema(question: str, max_tables: int = MAX_TABLES) -> str:
    """
    Embed the user question and return the relevant table schemas as a formatted
    string for injection into an LLM system prompt.

    Uses adaptive retrieval (Option B): every table whose similarity distance is
    within DISTANCE_THRESHOLD of the closest match is included, bounded by
    MIN_TABLES and max_tables. Simple queries get fewer tables; complex
    multi-table queries get more, avoiding silently-dropped tables.

    Args:
        question: The user's natural language query.
        max_tables: Hard cap on how many tables to return.

    Returns:
        A string containing the matched table schemas, ready to inject into a prompt.
    """
    client = llm.get_client()
    collection = _get_collection()

    response = client.embeddings.create(
        model=llm.model_for("embedding"), input=question
    )
    query_embedding = response.data[0].embedding

    # Query for all tables (capped), with distances, then filter adaptively.
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=max_tables,
        include=["documents", "distances"],
    )

    docs: list[str] = results["documents"][0]
    ids: list[str] = results["ids"][0]
    distances: list[float] = results["distances"][0]

    # Adaptive selection: keep tables within DISTANCE_THRESHOLD of the best match.
    best_distance = distances[0]
    selected: list[tuple[str, str]] = []
    for table_id, doc, dist in zip(ids, docs, distances):
        within_threshold = dist <= best_distance + DISTANCE_THRESHOLD
        if within_threshold or len(selected) < MIN_TABLES:
            selected.append((table_id, doc))

    selected = selected[:max_tables]

    matched_ids = [s[0] for s in selected]
    matched_docs = [s[1] for s in selected]

    formatted = "\n\n---\n\n".join(matched_docs)
    tables_used = ", ".join(matched_ids)

    return f"Relevant tables ({tables_used}):\n\n{formatted}"
