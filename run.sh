#!/usr/bin/env bash
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; BOLD='\033[1m'; NC='\033[0m'
info()    { echo -e "${GREEN}[run]${NC} $*"; }
warn()    { echo -e "${YELLOW}[warn]${NC} $*"; }
section() { echo -e "\n${BOLD}── $* ──${NC}"; }
die()     { echo -e "${RED}[error]${NC} $*" >&2; exit 1; }

cd "$(dirname "$0")"

# ── 0. Parse arguments ────────────────────────────────────────────────────────
SOURCE=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --source) SOURCE="$2"; shift 2 ;;
        *) die "Unknown argument: $1. Usage: ./run.sh [--source gmail|whatsapp]" ;;
    esac
done

if [[ -n "$SOURCE" && "$SOURCE" != "gmail" && "$SOURCE" != "whatsapp" ]]; then
    die "--source must be 'gmail' or 'whatsapp'"
fi

# ── 1. Virtual environment ────────────────────────────────────────────────────
section "Environment"
[[ -d ".venv" ]] || die ".venv not found — run setup.sh first"
source .venv/bin/activate
info "Virtual environment activated"

# ── 2. ChromaDB ───────────────────────────────────────────────────────────────
section "ChromaDB"
CHROMA_PORT="${CHROMA_PORT:-8000}"
CHROMA_DATA_DIR="${CHROMA_DATA_DIR:-./chroma-data}"

if nc -z localhost "${CHROMA_PORT}" 2>/dev/null; then
    info "Already running on port ${CHROMA_PORT}"

    # Show how many emails are indexed
    COUNT=$(python3 -c "
import chromadb, os
client = chromadb.HttpClient(host='localhost', port=${CHROMA_PORT})
gmail_col = client.get_or_create_collection(os.getenv('CHROMA_COLLECTION_GMAIL', 'emails'))
wa_col = client.get_or_create_collection(os.getenv('CHROMA_COLLECTION_WHATSAPP', 'whatsapp'))
print(f'gmail={gmail_col.count()}, whatsapp={wa_col.count()}')
" 2>/dev/null || echo "unknown")
    info "Indexed: ${COUNT}"
else
    info "Starting ChromaDB (data → ${CHROMA_DATA_DIR})..."
    mkdir -p "$CHROMA_DATA_DIR"
    nohup chroma run \
        --path "$CHROMA_DATA_DIR" \
        --host 0.0.0.0 \
        --port "$CHROMA_PORT" \
        > chroma.log 2>&1 &
    echo $! > chroma.pid
    info "ChromaDB process started (pid $(cat chroma.pid)), waiting for it to be ready..."

    for i in $(seq 1 60); do
        if nc -z localhost "${CHROMA_PORT}" 2>/dev/null; then
            info "ChromaDB ready after ${i}s"
            break
        fi
        sleep 1
        [[ $i -eq 60 ]] && die "ChromaDB did not start after 60s — check chroma.log"
    done
fi

# ── 3. Ollama ─────────────────────────────────────────────────────────────────
section "Ollama"
OLLAMA_PORT="${OLLAMA_PORT:-11434}"
OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.2}"

if nc -z localhost "${OLLAMA_PORT}" 2>/dev/null; then
    info "Already running on port ${OLLAMA_PORT}"
    if ollama list 2>/dev/null | grep -q "${OLLAMA_MODEL}"; then
        info "Model '${OLLAMA_MODEL}' is available"
    else
        warn "Model '${OLLAMA_MODEL}' not found — pulling now (this may take a while)..."
        ollama pull "${OLLAMA_MODEL}"
        info "Model '${OLLAMA_MODEL}' ready"
    fi
else
    warn "Ollama is not running on port ${OLLAMA_PORT}"
    warn "Start it with: ollama serve"
    warn "Then pull the model: ollama pull ${OLLAMA_MODEL}"
    warn "Process reconstruction will not work until Ollama is running"
fi

# ── 4. Ingest data (if --source provided) ────────────────────────────────────
if [[ -n "$SOURCE" ]]; then
    section "Ingestion ($SOURCE)"
    info "Running pipeline for source: $SOURCE"
    python pipeline.py --source "$SOURCE"
fi

# ── 5. Launch UI ──────────────────────────────────────────────────────────────
section "UI"
UI_PORT=7860

# Kill any process already holding the port
OLD_PID=$(lsof -ti :${UI_PORT} 2>/dev/null || true)
if [[ -n "$OLD_PID" ]]; then
    info "Killing stale process on port ${UI_PORT} (pid ${OLD_PID})..."
    kill "$OLD_PID" 2>/dev/null || true
    sleep 1
fi

info "Launching at http://127.0.0.1:${UI_PORT}"
info "Press Ctrl+C to stop"
echo ""
python app.py
