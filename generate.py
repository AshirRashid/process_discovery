"""
Two-stage LLM pipeline using Ollama:

1. Query expansion  — rewrites the user's process query into 3-4 document-level
                      sub-queries to improve ChromaDB retrieval coverage
2. Narrative generation — synthesises retrieved emails into a process narrative
"""

import ollama

from config import OLLAMA_HOST, OLLAMA_MODEL, OLLAMA_PORT
from query import query as chroma_query

_client = ollama.Client(host=f"http://{OLLAMA_HOST}:{OLLAMA_PORT}")


# ---------------------------------------------------------------------------
# Stage 1: query expansion
# ---------------------------------------------------------------------------

_EXPANSION_PROMPT = """\
You are helping retrieve emails that together describe a business process.

The user wants to understand: "{query}"

Write 3-4 short search queries, each describing a specific type of email \
that would be evidence of a step in this process. \
Phrase each as a description of an email \
(e.g. "an email submitting a request for...").

Return only the queries, one per line, no numbering or explanation.\
"""


def _expand_query(query: str, source: str) -> list[str]:
    print(f"\n[generate] Expanding query: '{query}' (source: {source})")
    resp = _client.chat(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": _EXPANSION_PROMPT.format(query=query)}],
    )
    lines = [l.strip() for l in resp["message"]["content"].strip().splitlines() if l.strip()]
    print(f"[generate] Sub-queries ({len(lines)}):")
    for i, l in enumerate(lines, 1):
        print(f"           {i}. {l}")
    return lines


# ---------------------------------------------------------------------------
# Stage 2: retrieval with deduplication
# ---------------------------------------------------------------------------

def _retrieve(query: str, sub_queries: list[str], source: str, n_per_query: int = 5) -> list[dict]:
    seen = set()
    results = []
    for q in sub_queries:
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

The following {n} messages were retrieved as evidence related to:
"{query}"

Your task is NOT to summarise these messages. Instead, reconstruct the underlying \
recurring process they reveal. Focus on:
- What type of process this is and what consistently triggers it
- The roles involved and how they hand off work to each other
- The repeating sequence of steps across multiple instances
- Where the process typically stalls, requires follow-up, or completes
- Any friction points: steps that appear redundant, delayed, or escalated

Speak in terms of patterns, not individual events. \
If only one instance is visible, note that explicitly. \
Do not invent steps not evidenced in the messages.

MESSAGES:
{emails}

PROCESS NARRATIVE:\
"""


def _format_emails(emails: list[dict]) -> str:
    lines = []
    for i, e in enumerate(emails, 1):
        lines.append(
            f"[{i}] From: {e['sender']} | Subject: {e['subject']} | Date: {e['date']}\n"
            f"{e['snippet']}"
        )
    return "\n\n".join(lines)


def _generate_narrative(query: str, emails: list[dict]) -> str:
    print(f"[generate] Generating narrative from {len(emails)} emails...")
    prompt = _NARRATIVE_PROMPT.format(
        n=len(emails),
        query=query,
        emails=_format_emails(emails),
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

def reconstruct(query: str, source: str = "gmail") -> tuple[list[dict], str]:
    """
    Returns (documents, narrative) for a given process query.
    documents — deduplicated list of retrieved result dicts
    narrative — LLM-generated process narrative
    """
    sub_queries = _expand_query(query, source)
    documents = _retrieve(query, sub_queries, source)
    if not documents:
        return [], f"No relevant documents found in '{source}'. Run pipeline.py --source {source} first."
    narrative = _generate_narrative(query, documents)
    return documents, narrative
