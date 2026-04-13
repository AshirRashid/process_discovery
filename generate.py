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


def _expand_query(query: str) -> list[str]:
    resp = _client.chat(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": _EXPANSION_PROMPT.format(query=query)}],
    )
    lines = resp["message"]["content"].strip().splitlines()
    return [l.strip() for l in lines if l.strip()]


# ---------------------------------------------------------------------------
# Stage 2: retrieval with deduplication
# ---------------------------------------------------------------------------

def _retrieve(query: str, sub_queries: list[str], n_per_query: int = 5) -> list[dict]:
    seen = set()
    results = []
    for q in sub_queries:
        for email in chroma_query(q, n_results=n_per_query):
            eid = email["subject"] + email["sender"]  # stable dedup key
            if eid not in seen:
                seen.add(eid)
                results.append(email)
    return results


# ---------------------------------------------------------------------------
# Stage 3: narrative generation
# ---------------------------------------------------------------------------

_NARRATIVE_PROMPT = """\
You are an expert in business process analysis.

Below are {n} emails retrieved as evidence for the process:
"{query}"

Write a concise narrative (3-5 sentences) covering:
- What the process is and what triggers it
- The typical sequence of steps
- Where it tends to stall, escalate, or complete

Only describe what is evidenced in the emails. Do not invent steps.

EMAILS:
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
    prompt = _NARRATIVE_PROMPT.format(
        n=len(emails),
        query=query,
        emails=_format_emails(emails),
    )
    resp = _client.chat(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp["message"]["content"].strip()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def reconstruct(query: str) -> tuple[list[dict], str]:
    """
    Returns (emails, narrative) for a given process query.
    emails  — deduplicated list of retrieved email dicts
    narrative — LLM-generated process narrative
    """
    sub_queries = _expand_query(query)
    emails = _retrieve(query, sub_queries)
    if not emails:
        return [], "No relevant emails found. Try ingesting more emails first."
    narrative = _generate_narrative(query, emails)
    return emails, narrative
