"""
Ingestion pipeline: fetch → clean → embed → ChromaDB upsert.

Supports two data sources:
  gmail     — fetches emails via Gmail API (default)
  whatsapp  — parses a WhatsApp _chat.txt export into conversation windows

Run directly:
    python pipeline.py                      # Gmail, default N_EMAILS
    python pipeline.py --source whatsapp    # WhatsApp
    python pipeline.py --source gmail -n 200
"""

import argparse
import hashlib
import os

import chromadb
from email_reply_parser import EmailReplyParser

from config import (
    CHROMA_COLLECTION_GMAIL,
    CHROMA_COLLECTION_WHATSAPP,
    CHROMA_HOST,
    CHROMA_PORT,
    EMBED_MODEL,
    N_EMAILS,
    WHATSAPP_CHAT_FILE,
)
from embeddings import BGEEmbeddings

_WHATSAPP_CHECKSUM_FILE = ".whatsapp_checksum"


def _file_checksum(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _checksum_matches() -> bool:
    if not os.path.exists(_WHATSAPP_CHECKSUM_FILE):
        return False
    with open(_WHATSAPP_CHECKSUM_FILE) as f:
        stored = f.read().strip()
    return stored == _file_checksum(WHATSAPP_CHAT_FILE)


def _save_checksum() -> None:
    with open(_WHATSAPP_CHECKSUM_FILE, "w") as f:
        f.write(_file_checksum(WHATSAPP_CHAT_FILE))

# ---------------------------------------------------------------------------
# Shared ChromaDB upsert
# ---------------------------------------------------------------------------

def _upsert(ids: list[str], documents: list[str], metadatas: list[dict], collection_name: str) -> dict:
    client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
    collection = client.get_or_create_collection(
        name=collection_name,
        embedding_function=BGEEmbeddings(EMBED_MODEL),
        metadata={"hnsw:space": "cosine"},
    )
    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    print(f"Upserted {len(ids)} documents → '{collection_name}'")
    return {"status": "done", "documents_saved": len(ids), "collection": collection_name}


# ---------------------------------------------------------------------------
# Gmail
# ---------------------------------------------------------------------------

_STRIP_SENTINELS = ("unsubscribe", "view this email in your browser")


def _clean_email(body: str) -> str:
    text = EmailReplyParser.parse_reply(body)
    lower = text.lower()
    for sentinel in _STRIP_SENTINELS:
        idx = lower.find(sentinel)
        if idx != -1:
            text = text[:idx]
            break
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()


def run_gmail(n: int = N_EMAILS) -> dict:
    from gmail_client import fetch_emails

    emails = fetch_emails(n)
    if not emails:
        print("No emails to process.")
        return {"status": "done", "documents_saved": 0}

    originals = [e for e in emails if not e.is_reply]
    print(f"Skipped {len(emails) - len(originals)} replies, processing {len(originals)} originals")

    ids, documents, metadatas = [], [], []
    for email in originals:
        body = _clean_email(email.body)
        if not body:
            continue
        ids.append(email.id)
        documents.append(
            f"From: {email.sender}\nSubject: {email.subject}\nDate: {email.date}\n\n{body}"
        )
        metadatas.append({
            "source": "gmail",
            "email_id": email.id,
            "thread_id": email.thread_id,
            "subject": email.subject,
            "sender": email.sender,
            "date": email.date,
        })

    return _upsert(ids, documents, metadatas, CHROMA_COLLECTION_GMAIL)


# ---------------------------------------------------------------------------
# WhatsApp
# ---------------------------------------------------------------------------

def run_whatsapp() -> dict:
    from whatsapp_client import fetch_windows

    if _checksum_matches():
        print("WhatsApp chat file unchanged — skipping ingestion.")
        return {"status": "skipped", "reason": "checksum match"}

    windows = fetch_windows()
    if not windows:
        print("No conversation windows parsed.")
        return {"status": "done", "documents_saved": 0}

    ids, documents, metadatas = [], [], []
    for w in windows:
        ids.append(w.id)
        documents.append(w.text)
        metadatas.append({
            "source": "whatsapp",
            "start_date": w.start.strftime("%Y-%m-%d %H:%M"),
            "end_date": w.end.strftime("%Y-%m-%d %H:%M"),
            "participants": ", ".join(w.participants),
            "message_count": len(w.messages),
        })

    result = _upsert(ids, documents, metadatas, CHROMA_COLLECTION_WHATSAPP)
    _save_checksum()
    return result


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest data into ChromaDB.")
    parser.add_argument(
        "--source", choices=["gmail", "whatsapp"], default="gmail",
        help="Data source to ingest (default: gmail)"
    )
    parser.add_argument(
        "-n", "--n-emails", type=int, default=N_EMAILS,
        help=f"Number of emails to fetch (gmail only, default: {N_EMAILS})"
    )
    args = parser.parse_args()

    if args.source == "gmail":
        result = run_gmail(args.n_emails)
    else:
        result = run_whatsapp()

    print("Pipeline complete:", result)
