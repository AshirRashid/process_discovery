# Spec: Process Reconstruction via RAG + Generation

## What it does
User enters a process-oriented query → LLM expands it into multiple document-level sub-queries → each sub-query retrieves emails from ChromaDB → results are unioned and deduplicated → LLM synthesizes a narrative describing the recurring process pattern those emails collectively reveal.

---

## Architecture

```
User query
    │
    ▼
Ollama LLM  ◄── query expansion
rewrites query into 3-4 document-level sub-queries
    │
    ▼
ChromaDB (existing)
each sub-query retrieves top N emails independently
    │
    ▼
Union + deduplicate results by email_id
    │
    ▼
Prompt builder
packages original query + deduplicated emails into a structured prompt
    │
    ▼
Ollama LLM  ◄── process narrative generation
generates narrative
    │
    ▼
Gradio UI
left: retrieved emails     right: process narrative
```

---

## Files

### New: `generate.py`
Two responsibilities:

**1. Query expansion**
Takes the user's raw process query and calls Ollama to rewrite it into 3-4 document-level sub-queries. Each sub-query is phrased as a description of an email that would represent one step or stage of the process.

Expansion prompt:
```
You are helping retrieve emails that together describe a business process.

The user wants to understand: "{query}"

Write 3-4 short search queries, each describing a specific type of email
that would be evidence of a step in this process. Phrase each as a
description of an email (e.g. "an email submitting a request for...").

Return only the queries, one per line, no numbering or explanation.
```

**2. Process narrative generation**
Takes the original query + deduplicated retrieved emails and returns a narrative string from Ollama.

Narrative prompt:
```
You are an expert in business process analysis.

Below are {n} emails retrieved as evidence for the process:
"{query}"

Write a concise narrative (3-5 sentences) covering:
- What the process is and what triggers it
- The typical sequence of steps
- Where it tends to stall, escalate, or complete

Only describe what is evidenced in the emails. Do not invent steps.

EMAILS:
[1] From: ... | Subject: ... | Date: ...
<snippet>

[2] ...

PROCESS NARRATIVE:
```

### `query.py`
No changes — `generate.py` calls `query()` directly for each sub-query.

### `app.py`
- Layout becomes two columns: left shows retrieved email cards, right shows the LLM narrative
- A loading indicator on the right while Ollama is generating
- Single search button triggers both retrieval and generation

### `config.py`
Three new variables:
- `OLLAMA_HOST` — default `localhost`
- `OLLAMA_PORT` — default `11434`
- `OLLAMA_MODEL` — default `llama3.2`

### `requirements.txt`
Add `ollama` — the official Python client

---

## Prompt structure

```
You are an expert in business process analysis.

Below are {n} emails retrieved because they are semantically related to:
"{query}"

Your task is to identify the recurring administrative process these emails
collectively describe. Write a concise narrative (3-5 sentences) covering:
- What the process is and what triggers it
- The typical sequence of steps
- Where it tends to stall, escalate, or complete

Only describe what is evidenced in the emails. Do not invent steps.

EMAILS:
[1] From: ... | Subject: ... | Date: ...
<snippet>

[2] ...

PROCESS NARRATIVE:
```

---

## Out of scope (for now)
- No thread reconstruction — emails are still individual documents
- No PII stripping — separate extension
- No confidence scoring on the narrative
- No caching of LLM responses
