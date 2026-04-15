# ReconDash 🛡️
### Local AI-Powered Web Reconnaissance Dashboard

> ⚠️ **For authorized targets only.** Only scan websites you own or have explicit written permission to test.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        ReconDash                                │
│                                                                 │
│  ┌──────────────┐    ┌───────────────────┐    ┌─────────────┐  │
│  │   Frontend   │───▶│  FastAPI Backend  │───▶│   Ollama    │  │
│  │  (HTML/JS)   │    │   (Python)        │    │  (Mistral)  │  │
│  └──────────────┘    └────────┬──────────┘    └─────────────┘  │
│                               │                                 │
│  ┌──────────────┐             │                                 │
│  │     n8n      │─────────────┘                                 │
│  │  (Workflow)  │          ┌──────────────┐                     │
│  └──────────────┘          │    Nikto     │                     │
│                             │  (via CLI)   │                     │
│                             └──────────────┘                    │
└─────────────────────────────────────────────────────────────────┘
```

## Project Structure

```
recon-dashboard/
├── backend/
│   ├── main.py                  # FastAPI app entry point
│   ├── requirements.txt         # Python dependencies
│   ├── routers/
│   │   ├── scan.py              # POST /scan/start
│   │   ├── status.py            # GET /scan/status, POST /scan/confirm
│   │   └── results.py           # GET /scan/result, GET /scan/history
│   ├── services/
│   │   ├── scan_store.py        # In-memory state store
│   │   ├── ollama_service.py    # Local LLM integration
│   │   └── nikto_service.py     # Secure Nikto subprocess runner
│   └── utils/
│       └── logger.py            # Rotating file + console logger
├── frontend/
│   └── index.html               # Single-file dashboard UI
├── n8n/
│   └── recon-workflow.json      # n8n workflow (import in UI)
├── setup.sh                     # One-shot Kali Linux setup script
└── README.md                    # This file
```

---

## Quick Start

### Prerequisites (Kali Linux)
```bash
# All-in-one setup (recommended):
chmod +x setup.sh
./setup.sh
```

### Manual Setup

#### 1. Install Nikto
```bash
sudo apt update && sudo apt install -y nikto
nikto -Version   # verify
```

#### 2. Install & Start Ollama
```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Start server (keep this terminal open, or use & to background it)
ollama serve

# In a new terminal — pull a model (~4GB, one-time download)
ollama pull mistral
# Alternatives: ollama pull llama3 | ollama pull codellama
```

#### 3. Start Python Backend
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py
# → http://127.0.0.1:8000
```

#### 4. Open Dashboard
```
http://127.0.0.1:8000
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/scan/start` | Start recon: resolve IP, get AI assessment |
| `GET`  | `/scan/status/{scan_id}` | Poll current scan status |
| `POST` | `/scan/confirm` | Human-in-the-loop: confirm or skip Nikto |
| `GET`  | `/scan/result/{scan_id}` | Get full parsed results |
| `GET`  | `/scan/history` | List all scan sessions |
| `GET`  | `/health` | API health check |
| `GET`  | `/api/docs` | Swagger UI |

### Example: Full workflow via curl
```bash
# 1. Start scan
curl -X POST http://localhost:8000/scan/start \
  -H "Content-Type: application/json" \
  -d '{"target_url": "https://example.com"}'
# → {"scan_id": "abc12345", "domain": "example.com", "ip_address": "93.184.216.34", ...}

# 2. Confirm Nikto scan
curl -X POST http://localhost:8000/scan/confirm \
  -H "Content-Type: application/json" \
  -d '{"scan_id": "abc12345", "confirmed": true}'

# 3. Poll status
curl http://localhost:8000/scan/status/abc12345

# 4. Get results
curl http://localhost:8000/scan/result/abc12345
```

---

## n8n Workflow Integration

### Setup n8n
```bash
# Install (requires Node.js)
npm install -g n8n

# Start n8n (http://localhost:5678)
n8n start
```

### Import Workflow
1. Open http://localhost:5678
2. Click **New Workflow**
3. Click **⋯ menu → Import from file**
4. Select `n8n/recon-workflow.json`
5. Click **Activate**

### Trigger via n8n webhook
```bash
curl -X POST http://localhost:5678/webhook/recon-trigger \
  -H "Content-Type: application/json" \
  -d '{"target_url": "https://example.com"}'
```

The n8n workflow:
1. Validates the URL
2. Calls `/scan/start` on the Python backend
3. Evaluates Ollama's AI assessment
4. Auto-confirms if AI approves (no caution language detected)
5. Fetches and stores results

---

## Security Design

| Concern | Mitigation |
|---------|------------|
| Command injection | `shell=False`, arguments as list, URL sanitized before passing to Nikto |
| SSRF / private IP scanning | Blocks localhost, 127.x, 10.x, 192.168.x, 172.16.x |
| URL validation | Regex + urlparse; must be http/https scheme |
| Output size | Capped at 50,000 chars to prevent memory exhaustion |
| Scan timeout | 5-minute hard limit on Nikto subprocess |
| CORS | Only allows localhost:8000 and localhost:3000 |
| Logging | All scans, confirmations, and errors logged with rotating files |

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API endpoint |
| `OLLAMA_MODEL` | `mistral` | Model to use (mistral, llama3, etc.) |
| `OLLAMA_TIMEOUT` | `60` | Seconds to wait for Ollama response |

---

## Troubleshooting

**Ollama shows as offline in dashboard:**
```bash
ollama serve       # start the server
ollama list        # confirm model is downloaded
```

**Nikto not found:**
```bash
sudo apt install nikto
which nikto        # should show /usr/bin/nikto
```

**Backend won't start (port in use):**
```bash
sudo lsof -i :8000
kill -9 <PID>
```

**Scan times out:**
- Nikto is slow by design (thorough); 5-minute timeout is set
- For faster tests add `-Tuning 1` flag in `nikto_service.py`

---

## Bonus: Adding Nmap (Next Steps)

To add Nmap scanning, follow the same pattern as `nikto_service.py`:
1. Create `services/nmap_service.py`
2. Build command: `["nmap", "-sV", "-Pn", "--open", safe_host]`
3. Add a new router endpoint `/scan/nmap`
4. Add a "Run Nmap?" confirmation in the UI

---

## Disclaimer

This tool is built for **authorized security testing only**. Scanning systems without permission may violate the Computer Fraud and Abuse Act (CFAA), Computer Misuse Act, or equivalent laws in your jurisdiction.

**Always obtain explicit written authorization before scanning any target.**
