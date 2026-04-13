# Agentic Process Discovery (v2)

Reconstructs hidden administrative workflows from unstructured communications (Gmail, WhatsApp) using local embeddings, ChromaDB, and a local LLM via Ollama.

---

## Agent Description

> **Copy this section verbatim when passing context to another AI agent.**

### High-Level Idea

This system implements **Agentic Process Discovery (APD)** — a technique for reverse-engineering recurring administrative processes (e.g. "expense approvals", "meeting scheduling", "project handoffs") from unstructured communication data.

The user provides a loose natural-language topic. The system:
1. Uses an LLM to generate targeted retrieval queries that surface evidence of different process stages
2. Retrieves semantically relevant documents from a local vector store (ChromaDB)
3. Uses the LLM again to synthesise a structured process narrative — decomposed into ordered, discrete subtasks

PII (people names, phone numbers) is anonymised at display time using spaCy NER + regex, with a shared entity map so the same person always maps to the same label within a single result.

Data sources (Gmail, WhatsApp) are kept in separate ChromaDB collections and selected at query time via a UI toggle.

### Technology Stack

| Component | Technology |
|---|---|
| Embedding model | `BAAI/bge-base-en-v1.5` via `sentence-transformers` (runs locally) |
| Vector store | ChromaDB (HTTP client, cosine similarity) |
| LLM | `llama3.2` via Ollama (runs locally) |
| NER / PII masking | spaCy `en_core_web_sm` + regex |
| UI | Gradio `gr.Blocks` |
| Gmail ingestion | Gmail API (OAuth2 readonly) |
| WhatsApp ingestion | `_chat.txt` export parser |

### Key Files

| File | Role |
|---|---|
| `config.py` | Central config with env var overrides |
| `embeddings.py` | `BGEEmbeddings` wrapping SentenceTransformer for ChromaDB |
| `gmail_client.py` | Gmail OAuth2 fetch; reply detection via `In-Reply-To` header |
| `whatsapp_client.py` | `_chat.txt` parser; groups messages into conversation windows by 30-min gap |
| `pipeline.py` | Ingestion: Gmail → `emails` collection, WhatsApp → `whatsapp` collection |
| `query.py` | Single `query(text, n_results, source)` function routing to correct collection |
| `generate.py` | Two-stage LLM pipeline: discovery query generation → process narrative |
| `ner.py` | Display-time PII anonymisation (PERSON + PHONE) |
| `app.py` | Gradio UI — topic input, narrative output, evidence accordion |
| `run.sh` | Orchestration: starts ChromaDB, optionally runs ingestion, launches UI |

---

### Indexing Flow

```mermaid
flowchart TD
    subgraph Gmail
        G1[Gmail API OAuth2] --> G2[Fetch N emails]
        G2 --> G3[Filter replies via In-Reply-To header]
        G3 --> G4[Clean body with EmailReplyParser]
    end

    subgraph WhatsApp
        W1[_chat.txt export] --> W2[Parse messages regex DD/MM/YYYY format]
        W2 --> W3[Group into ConversationWindows 30-min gap threshold]
        W3 --> W4[MD5 checksum guard skip if unchanged]
    end

    G4 --> EMB[Embed with BAAI/bge-base-en-v1.5 L2-normalised]
    W4 --> EMB

    EMB --> CHROMA{ChromaDB}
    CHROMA --> C1[(Collection: emails Gmail documents)]
    CHROMA --> C2[(Collection: whatsapp Conversation windows)]
```

---

### Query / Inference Flow

```mermaid
flowchart TD
    U[User enters topic e.g. expense approvals] --> SRC[Select source Gmail or WhatsApp]

    SRC --> LLM1[LLM: Discovery Query Generation llama3.2 via Ollama]
    LLM1 --> Q[4-5 stage-targeted queries initiation delegation tracking stalling resolution]

    Q --> RET[ChromaDB retrieval per query top-N results]
    RET --> DEDUP[Deduplicate by subject and sender]

    DEDUP --> LLM2[LLM: Process Narrative Generation llama3.2 via Ollama]
    LLM2 --> NAR[Structured process narrative ordered subtasks with trigger owner output and friction points]

    DEDUP --> DOCS[Retrieved evidence documents]

    NAR --> NER[NER anonymisation spaCy PERSON + regex PHONE shared entity map]
    DOCS --> NER

    NER --> UI[Gradio UI]
    UI --> P1[Process Narrative primary full-width]
    UI --> P2[Evidence accordion collapsed by default]
```

---

## Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com/) with `llama3.2` pulled (`ollama pull llama3.2`)
- Google Cloud project with Gmail API enabled (for Gmail ingestion)

---

## Setup

```bash
cd v2
bash setup.sh
```

This creates a `.venv`, installs dependencies, and starts ChromaDB.

### Manual setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
chroma run --path ./chroma-data --host 0.0.0.0 --port 8000
```

### Gmail credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/) → enable Gmail API
2. Create an OAuth 2.0 Client ID (Desktop app) → download the JSON
3. Place it in `v2/` and update `CREDENTIALS_FILE` in `config.py` if the filename differs

---

## Usage

### Run the UI

```bash
bash run.sh                  # Gmail only
bash run.sh --source gmail   # ingest Gmail then launch
bash run.sh --source whatsapp  # ingest WhatsApp then launch
```

Place your WhatsApp export at `data/_chat.txt` before running with `--source whatsapp`.

### Ingest manually

```bash
python pipeline.py --source gmail
python pipeline.py --source whatsapp
```

### Query from CLI

```bash
python query.py -q "a message where someone requests approval for an expense"
python query.py -q "a message where someone requests approval for an expense" --source whatsapp
N_RESULTS=10 python query.py -q "meeting scheduling follow-up"
```

---

## Configuration

All settings can be overridden with environment variables:

| Variable | Default | Description |
|---|---|---|
| `CREDENTIALS_FILE` | `gmail_main_new_secret.json` | OAuth credentials filename |
| `CHROMA_HOST` | `localhost` | ChromaDB host |
| `CHROMA_PORT` | `8000` | ChromaDB port |
| `CHROMA_COLLECTION_GMAIL` | `emails` | Gmail ChromaDB collection |
| `CHROMA_COLLECTION_WHATSAPP` | `whatsapp` | WhatsApp ChromaDB collection |
| `EMBED_MODEL` | `BAAI/bge-base-en-v1.5` | Embedding model |
| `N_EMAILS` | `500` | Emails to fetch per pipeline run |
| `WHATSAPP_CHAT_FILE` | `data/_chat.txt` | WhatsApp export path |
| `WINDOW_GAP_MINUTES` | `30` | Gap threshold for conversation windows |
| `OLLAMA_HOST` | `localhost` | Ollama host |
| `OLLAMA_PORT` | `11434` | Ollama port |
| `OLLAMA_MODEL` | `llama3.2` | Ollama model name |
