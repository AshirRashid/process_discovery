import os

# Disable ChromaDB's broken telemetry client (bug in 1.0.0)
os.environ["ANONYMIZED_TELEMETRY"] = "false"

# Gmail
CREDENTIALS_FILE = os.getenv("CREDENTIALS_FILE", "gmail_main_new_secret.json")
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# ChromaDB
CHROMA_HOST = os.getenv("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
CHROMA_COLLECTION_GMAIL = os.getenv("CHROMA_COLLECTION_GMAIL", "emails")
CHROMA_COLLECTION_WHATSAPP = os.getenv("CHROMA_COLLECTION_WHATSAPP", "whatsapp")

# Embeddings
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-base-en-v1.5")

# Pipeline
N_EMAILS = int(os.getenv("N_EMAILS", "500"))

# WhatsApp
WHATSAPP_CHAT_FILE = os.getenv("WHATSAPP_CHAT_FILE", "data/_chat.txt")
WINDOW_GAP_MINUTES = int(os.getenv("WINDOW_GAP_MINUTES", "30"))

# Ollama
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "localhost")
OLLAMA_PORT = int(os.getenv("OLLAMA_PORT", "11434"))
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
