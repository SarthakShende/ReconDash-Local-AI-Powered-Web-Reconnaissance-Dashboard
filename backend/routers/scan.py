"""
Scan Router — handles /scan/start
Validates input, resolves domain/IP, calls Ollama for AI validation,
stores scan state in memory (extend to DB as needed).
"""

import re
import socket
import uuid
from datetime import datetime
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from services.ollama_service import ask_ollama
from services.scan_store import scan_store
from utils.logger import setup_logger

logger = setup_logger("scan_router")
router = APIRouter()


# ── Request / Response Models ─────────────────────────────────────────────────

class ScanStartRequest(BaseModel):
    target_url: str

    @field_validator("target_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        # Must start with http:// or https://
        if not re.match(r"^https?://", v, re.IGNORECASE):
            raise ValueError("URL must start with http:// or https://")
        parsed = urlparse(v)
        if not parsed.netloc:
            raise ValueError("URL must contain a valid domain/host.")
        # Block private/loopback ranges from being scanned (safety guard)
        hostname = parsed.hostname or ""
        blocked = ["localhost", "127.", "0.0.0.0", "::1", "169.254.", "10.", "192.168.", "172."]
        for b in blocked:
            if hostname.startswith(b) or hostname == b.rstrip("."):
                raise ValueError(
                    f"Scanning local/private addresses is disabled. Target: {hostname}"
                )
        return v


class ScanStartResponse(BaseModel):
    scan_id: str
    status: str
    domain: str
    ip_address: str
    ai_assessment: str
    message: str


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/start", response_model=ScanStartResponse)
async def start_scan(req: ScanStartRequest):
    """
    Step 1 — Accept URL, resolve domain → IP, ask Ollama to validate/assess.
    Returns scan_id and AI assessment; user must confirm before Nikto runs.
    """
    scan_id = str(uuid.uuid4())
    target_url = req.target_url
    parsed = urlparse(target_url)
    domain = parsed.netloc.split(":")[0]  # strip port if present

    logger.info(f"[{scan_id}] New scan requested: {target_url}")

    # ── 1. Resolve IP ─────────────────────────────────────────────────────────
    try:
        ip_address = socket.gethostbyname(domain)
        logger.info(f"[{scan_id}] Resolved {domain} → {ip_address}")
    except socket.gaierror as e:
        logger.warning(f"[{scan_id}] DNS resolution failed: {e}")
        raise HTTPException(status_code=422, detail=f"Cannot resolve domain '{domain}': {e}")

    # ── 2. AI Assessment (Ollama) ─────────────────────────────────────────────
    ai_prompt = f"""You are a cybersecurity assistant helping a security engineer assess a target.
The user wants to run a web vulnerability scan on: {target_url}
Domain: {domain}
Resolved IP: {ip_address}

In 2-3 concise sentences:
1. Confirm whether this looks like a valid, public web target.
2. Mention one relevant thing to note before scanning (e.g., CDN, WAF likelihood, common ports).
3. End with: "Recommend proceeding with Nikto scan." or "Caution advised before scanning."

Be direct and technical. No markdown."""

    ai_assessment = await ask_ollama(ai_prompt)
    logger.info(f"[{scan_id}] AI assessment received ({len(ai_assessment)} chars)")

    # ── 3. Store scan state ───────────────────────────────────────────────────
    scan_store[scan_id] = {
        "scan_id": scan_id,
        "target_url": target_url,
        "domain": domain,
        "ip_address": ip_address,
        "ai_assessment": ai_assessment,
        "status": "awaiting_confirmation",
        "created_at": datetime.utcnow().isoformat(),
        "nikto_output": None,
        "parsed_results": None,
        "completed_at": None,
    }

    return ScanStartResponse(
        scan_id=scan_id,
        status="awaiting_confirmation",
        domain=domain,
        ip_address=ip_address,
        ai_assessment=ai_assessment,
        message="Recon complete. Awaiting user confirmation to run Nikto scan.",
    )
