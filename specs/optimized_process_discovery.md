# Spec: Optimized Process Discovery Flow

## Motivation
The current flow requires the user to write a well-formed retrieval query, which places too much burden on the user and produces inconsistent results. The framework's goal is process discovery — the system should own the retrieval strategy entirely. The user should only need to describe a topic.

---

## Proposed Flow

```
User enters a topic prompt (loose, natural language)
    │
    ▼
LLM generates optimized discovery queries (replaces manual query expansion)
These are document-level retrieval queries tuned for process discovery,
not paraphrases of the user's input
    │
    ▼
ChromaDB retrieval
Each discovery query retrieves top N documents independently
Results are unioned and deduplicated
    │
    ▼
NER anonymisation (existing, display time)
    │
    ▼
LLM generates process narrative (existing prompt)
    │
    ▼
UI shows:
  - Process narrative (primary, always visible)
  - Retrieved evidence (secondary, collapsed by default)
```

---

## Changes from Current Flow

| | Current | Proposed |
|---|---|---|
| User input | Retrieval query (must be precise) | Topic prompt (loose description) |
| Query expansion | Paraphrases user query | Generates discovery-optimized queries from topic |
| Retrieved docs | Primary output, always visible | Secondary, collapsed under "Evidence" |
| Narrative | Secondary output | Primary output |
| User query shown in narrative prompt | Yes | No — replaced by topic |

---

## New Discovery Query Generation Prompt

The key change is in how the LLM generates retrieval queries. Instead of paraphrasing the user's query, it generates queries specifically designed to surface process evidence:

```
You are an expert in Agentic Process Discovery.

A user wants to discover the administrative processes around:
"{topic}"

Generate 4-5 document-level search queries that together would retrieve
emails or messages that reveal the different stages of this process.

Each query should target a different stage:
- How the process gets initiated (requests, triggers)
- How work is assigned or delegated
- How progress is communicated or tracked
- How the process stalls or requires follow-up
- How the process completes or gets resolved

Phrase each as a description of a message
(e.g. "a message where someone requests approval for...").
Return only the queries, one per line, no numbering or explanation.
```

---

## UI Changes

### Input
- Replace `gr.Textbox` labelled "Query" with one labelled "Topic"
- Placeholder: `"e.g. meeting scheduling, expense approvals, project handoffs"`
- Remove default pre-filled query — user should describe their domain

### Output layout
- **Process narrative** — full width, always visible, rendered as markdown
- **Evidence** — collapsible `gr.Accordion` below the narrative
  - Contains the retrieved document cards (existing format)
  - Collapsed by default, labelled "Evidence (N documents)"

---

## Files to Change

| File | Change |
|---|---|
| `generate.py` | Replace `_expand_query()` prompt with discovery-optimized version; rename function to `_generate_discovery_queries()` |
| `app.py` | Replace query textbox with topic prompt; restructure layout — narrative full width, docs in accordion |

## Files unchanged
`query.py`, `pipeline.py`, `whatsapp_client.py`, `gmail_client.py`, `ner.py`, `embeddings.py`, `config.py`

---

## Out of scope
- Automatic topic inference (system discovers processes without any user input)
- Multi-topic queries in one session
- Saving or exporting the narrative
