"""
Policy retriever — RAG over the embedded policy documents.

Embeds a query and returns the most relevant policy documents from the Chroma
'policy_docs' collection. Mirrors the schema retriever's adaptive selection so
simple queries get a couple of policies and broad ones get more, bounded.
"""

import os

import chromadb

from app.core import llm

CHROMA_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "chroma_db")
COLLECTION_NAME = "policy_docs"

MAX_POLICIES = 4  # hard cap on returned documents
MIN_POLICIES = 1  # always return at least the best match
DISTANCE_THRESHOLD = 0.5  # include docs within this distance of the best match

_collection: chromadb.Collection | None = None


def _get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        chroma = chromadb.PersistentClient(path=CHROMA_PATH)
        _collection = chroma.get_collection(COLLECTION_NAME)
    return _collection


def retrieve_relevant_policies(query: str, max_policies: int = MAX_POLICIES) -> list[dict]:
    """Return the policy documents most relevant to the query.

    Args:
        query:        Natural-language description of the situation or question.
        max_policies: Hard cap on how many documents to return.

    Returns:
        A list of {id, title, text, distance} dicts, ordered by relevance.
    """
    client = llm.get_client()
    collection = _get_collection()

    response = client.embeddings.create(model=llm.model_for("embedding"), input=query)
    query_embedding = response.data[0].embedding

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=max_policies,
        include=["documents", "distances", "metadatas"],
    )

    docs: list[str] = results["documents"][0]
    ids: list[str] = results["ids"][0]
    distances: list[float] = results["distances"][0]
    metadatas: list[dict] = results["metadatas"][0]

    if not docs:
        return []

    best_distance = distances[0]
    selected: list[dict] = []
    for doc_id, doc, dist, meta in zip(ids, docs, distances, metadatas):
        within_threshold = dist <= best_distance + DISTANCE_THRESHOLD
        if within_threshold or len(selected) < MIN_POLICIES:
            selected.append(
                {
                    "id": doc_id,
                    "title": (meta or {}).get("title", doc_id),
                    "text": doc,
                    "distance": dist,
                }
            )

    return selected[:max_policies]
