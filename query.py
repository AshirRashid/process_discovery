"""
Query ChromaDB for event-related content.

Run directly:
    python query.py
    python query.py -q "meeting tomorrow" --source whatsapp
    python query.py -q "dentist appointment" -n 10
"""

import argparse
import os

import chromadb

from config import (
    CHROMA_COLLECTION_GMAIL,
    CHROMA_COLLECTION_WHATSAPP,
    CHROMA_HOST,
    CHROMA_PORT,
    EMBED_MODEL,
)
from embeddings import BGEEmbeddings

DEFAULT_QUERY = "an email asking me to join a meeting or call at a scheduled time"
N_RESULTS = int(os.getenv("N_RESULTS", "5"))

COLLECTIONS = {
    "gmail": CHROMA_COLLECTION_GMAIL,
    "whatsapp": CHROMA_COLLECTION_WHATSAPP,
}


def query(
    text: str = DEFAULT_QUERY,
    n_results: int = N_RESULTS,
    source: str = "gmail",
) -> list[dict]:
    collection_name = COLLECTIONS[source]
    client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)

    try:
        collection = client.get_collection(
            name=collection_name,
            embedding_function=BGEEmbeddings(EMBED_MODEL),
        )
    except Exception as exc:
        raise RuntimeError(
            f"Collection '{collection_name}' not found — run pipeline.py --source {source} first."
        ) from exc

    results = collection.query(
        query_texts=[text],
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )

    return [
        {
            "subject": meta.get("subject", meta.get("start_date", "N/A")),
            "sender": meta.get("sender", meta.get("participants", "N/A")),
            "date": meta.get("date", meta.get("start_date", "N/A")),
            "score": round(1.0 - dist, 3),
            "snippet": doc[:300].replace("\n", " "),
            "source": meta.get("source", source),
        }
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        )
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Query indexed data for relevant content.")
    parser.add_argument("-q", "--query", default=DEFAULT_QUERY)
    parser.add_argument("-n", "--n-results", type=int, default=N_RESULTS)
    parser.add_argument("--source", choices=["gmail", "whatsapp"], default="gmail")
    args = parser.parse_args()

    for i, r in enumerate(query(args.query, args.n_results, args.source), 1):
        print(f"\n[{i}]  score={r['score']}  source={r['source']}")
        print(f"     Subject : {r['subject']}")
        print(f"     From    : {r['sender']}")
        print(f"     Date    : {r['date']}")
        print(f"     Snippet : {r['snippet']}...")
