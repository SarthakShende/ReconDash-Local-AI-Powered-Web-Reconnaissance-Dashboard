#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
#  ReconDash — Kali Linux Setup & Launch Script
#  Run: chmod +x setup.sh && ./setup.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

log()  { echo -e "${GREEN}[✔]${RESET} $1"; }
warn() { echo -e "${YELLOW}[!]${RESET} $1"; }
err()  { echo -e "${RED}[✗]${RESET} $1"; }
head() { echo -e "\n${CYAN}${BOLD}── $1 ──${RESET}"; }

echo -e "${CYAN}${BOLD}"
echo "  ██████╗ ███████╗ ██████╗ ██████╗ ███╗   ██╗"
echo "  ██╔══██╗██╔════╝██╔════╝██╔═══██╗████╗  ██║"
echo "  ██████╔╝█████╗  ██║     ██║   ██║██╔██╗ ██║"
echo "  ██╔══██╗██╔══╝  ██║     ██║   ██║██║╚██╗██║"
echo "  ██║  ██║███████╗╚██████╗╚██████╔╝██║ ╚████║"
echo "  ╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═══╝"
echo "  ██████╗  █████╗ ███████╗██╗  ██╗"
echo "  ██╔══██╗██╔══██╗██╔════╝██║  ██║"
echo "  ██║  ██║███████║███████╗███████║"
echo "  ██║  ██║██╔══██║╚════██║██╔══██║"
echo "  ██████╔╝██║  ██║███████║██║  ██║"
echo "  ╚═════╝ ╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝"
echo -e "${RESET}"
echo -e "  Local AI-Powered Web Recon Dashboard"
echo -e "  For authorized targets ONLY\n"

# ── 1. System deps ─────────────────────────────────────────────────────────
head "Step 1: System Dependencies"
sudo apt-get update -qq
sudo apt-get install -y nikto python3 python3-venv python3-pip curl
log "System packages installed"

# Check Nikto
if command -v nikto &>/dev/null; then
  log "Nikto: $(nikto -Version 2>&1 | head -1)"
else
  err "Nikto installation failed. Try: sudo apt install nikto"
  exit 1
fi

# ── 2. Python venv ─────────────────────────────────────────────────────────
head "Step 2: Python Virtual Environment"
cd "$(dirname "$0")/backend"
# Remove stale venv if it exists (avoids cached broken wheels)
rm -rf venv
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip -q
PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1 pip install -r requirements.txt
log "Python environment ready"
cd ..

# ── 3. Ollama ─────────────────────────────────────────────────────────────
head "Step 3: Ollama (Local LLM)"
if ! command -v ollama &>/dev/null; then
  warn "Ollama not found — installing..."
  curl -fsSL https://ollama.com/install.sh | sh
  log "Ollama installed"
else
  log "Ollama already installed: $(ollama --version 2>/dev/null || echo 'version unknown')"
fi

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags &>/dev/null; then
  warn "Starting Ollama server in background..."
  ollama serve &>/tmp/ollama.log &
  sleep 3
  log "Ollama server started (PID: $!)"
else
  log "Ollama already running"
fi

# Pull model if not present
OLLAMA_MODEL="${OLLAMA_MODEL:-mistral}"
if ollama list 2>/dev/null | grep -q "$OLLAMA_MODEL"; then
  log "Model '$OLLAMA_MODEL' already pulled"
else
  warn "Pulling model '$OLLAMA_MODEL' (~4GB, one-time)..."
  ollama pull "$OLLAMA_MODEL"
  log "Model '$OLLAMA_MODEL' ready"
fi

# ── 4. n8n (optional) ─────────────────────────────────────────────────────
head "Step 4: n8n (Optional - Workflow Automation)"
if command -v n8n &>/dev/null; then
  log "n8n already installed"
else
  if command -v npm &>/dev/null; then
    warn "Installing n8n globally (requires Node.js)..."
    npm install -g n8n
    log "n8n installed. Start with: n8n start"
  else
    warn "Node.js/npm not found. Install Node.js to use n8n:"
    warn "  sudo apt install nodejs npm"
    warn "  npm install -g n8n"
    warn "Skipping n8n (backend + frontend will still work without it)"
  fi
fi

# ── 5. Launch backend ─────────────────────────────────────────────────────
head "Step 5: Launch ReconDash Backend"
echo ""
echo -e "${BOLD}Starting FastAPI backend...${RESET}"
echo -e "  API:      ${CYAN}http://127.0.0.1:8000${RESET}"
echo -e "  Frontend: ${CYAN}http://127.0.0.1:8000${RESET}"
echo -e "  API Docs: ${CYAN}http://127.0.0.1:8000/api/docs${RESET}"
echo ""
echo -e "${YELLOW}Press Ctrl+C to stop${RESET}\n"

cd backend
source venv/bin/activate
python main.py
