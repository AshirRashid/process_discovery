"""
Process discovery pipeline using Ollama:

1. Discovery query generation — generates retrieval queries optimized for
   surfacing process evidence across different stages (initiation, delegation,
   tracking, stalling, resolution)
2. Narrative generation — synthesises retrieved documents into a process narrative
"""

import ollama

from config import OLLAMA_HOST, OLLAMA_MODEL, OLLAMA_PORT
from query import query as chroma_query

_client = ollama.Client(host=f"http://{OLLAMA_HOST}:{OLLAMA_PORT}")


# ---------------------------------------------------------------------------
# Stage 1: discovery query generation
# ---------------------------------------------------------------------------

_DISCOVERY_QUERY_PROMPT = """\
You are an expert in Agentic Process Discovery.

A user wants to discover the administrative processes around:
"{topic}"

Generate 4-5 document-level search queries that together would retrieve \
emails or messages revealing the different stages of this process.

Each query should target a different stage:
- How the process gets initiated (requests, triggers)
- How work is assigned or delegated
- How progress is communicated or tracked
- How the process stalls or requires follow-up
- How the process completes or gets resolved

Phrase each as a description of a message \
(e.g. "a message where someone requests approval for...").
Return only the queries, one per line, no numbering or explanation.\
"""


def _generate_discovery_queries(topic: str, source: str) -> list[str]:
    print(f"\n[generate] Generating discovery queries for topic: '{topic}' (source: {source})")
    resp = _client.chat(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": _DISCOVERY_QUERY_PROMPT.format(topic=topic)}],
    )
    lines = [l.strip() for l in resp["message"]["content"].strip().splitlines() if l.strip()]
    print(f"[generate] Discovery queries ({len(lines)}):")
    for i, l in enumerate(lines, 1):
        print(f"           {i}. {l}")
    return lines


# ---------------------------------------------------------------------------
# Stage 2: retrieval with deduplication
# ---------------------------------------------------------------------------

def _retrieve(topic: str, discovery_queries: list[str], source: str, n_per_query: int = 5) -> list[dict]:
    seen = set()
    results = []
    for q in discovery_queries:
        hits = chroma_query(q, n_results=n_per_query, source=source)
        new = [e for e in hits if (e["subject"] + e["sender"]) not in seen]
        for e in new:
            seen.add(e["subject"] + e["sender"])
            results.append(e)
        print(f"[generate] '{q[:60]}' → {len(hits)} hits, {len(new)} new")
    print(f"[generate] Total unique documents retrieved: {len(results)}")
    return results


# ---------------------------------------------------------------------------
# Stage 3: narrative generation
# ---------------------------------------------------------------------------

_NARRATIVE_PROMPT = """\
You are an expert in Agentic Process Discovery — identifying hidden administrative \
workflows from unstructured communications.

The following {n} messages were retrieved as evidence for the process domain:
"{topic}"

Your task is NOT to summarise these messages. Instead, reconstruct the underlying \
recurring process they reveal.

MOST IMPORTANT: Decompose the process into a clear, ordered sequence of discrete \
subtasks. Each subtask should be a concrete, atomic step that can be assigned, \
tracked, or automated independently. Number them explicitly.

For each subtask also note:
- What triggers it (who acts, what event or output from the previous step)
- Who is responsible
- What the expected output or handoff is

Then provide supporting context:
- Where the process typically stalls, requires follow-up, or completes
- Any friction points: steps that appear redundant, delayed, or escalated

Speak in terms of patterns, not individual events. \
If only one instance is visible, note that explicitly. \
Do not invent steps not evidenced in the messages.

MESSAGES:
{documents}

PROCESS NARRATIVE:\
"""


def _format_documents(documents: list[dict]) -> str:
    return "\n\n".join(
        f"[{i}] From: {d['sender']} | Subject: {d['subject']} | Date: {d['date']}\n{d['snippet']}"
        for i, d in enumerate(documents, 1)
    )


def _generate_narrative(topic: str, documents: list[dict]) -> str:
    print(f"[generate] Generating narrative from {len(documents)} documents...")
    prompt = _NARRATIVE_PROMPT.format(
        n=len(documents),
        topic=topic,
        documents=_format_documents(documents),
    )
    resp = _client.chat(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    narrative = resp["message"]["content"].strip()
    print(f"[generate] Narrative generated ({len(narrative)} chars)")
    return narrative


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def reconstruct(topic: str, source: str = "gmail") -> tuple[list[dict], str]:
    """
    Returns (documents, narrative) for a given process topic.
    documents — deduplicated evidence retrieved from ChromaDB
    narrative — LLM-generated process discovery narrative
    """
    discovery_queries = _generate_discovery_queries(topic, source)
    documents = _retrieve(topic, discovery_queries, source)
    if not documents:
        return [], f"No relevant documents found in '{source}'. Run pipeline.py --source {source} first."
    narrative = _generate_narrative(topic, documents)
    return documents, narrative
