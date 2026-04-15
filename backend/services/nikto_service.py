"""
Nikto Service — SAFE + STREAMING VERSION

Fixes:
- Prevents DDoS-like behavior (rate limiting)
- Streams output live (no UI freeze)
- Adds safe scan mode
- Better status updates
"""

import re
import asyncio
import subprocess
from datetime import datetime
from urllib.parse import urlparse

from services.scan_store import scan_store
from utils.logger import setup_logger

logger = setup_logger("nikto_service")

NIKTO_TIMEOUT_SECONDS = 300
MAX_OUTPUT_CHARS = 50_000

# 🔐 SAFE MODE (IMPORTANT)
SAFE_MODE = True

# ── Severity classifier ─────────────────────────────────────────

SEVERITY_PATTERNS = {
    "HIGH": [
        r"SQL injection", r"XSS", r"remote file inclusion",
        r"command execution", r"directory traversal",
        r"code execution", r"RCE", r"authentication bypass",
    ],
    "MEDIUM": [
        r"outdated", r"misconfiguration", r"information disclosure",
        r"clickjacking", r"CSRF", r"insecure", r"missing header",
    ],
    "LOW": [
        r"robots\.txt", r"directory listing", r"OPTIONS",
        r"TRACE", r"server header",
    ],
}

def classify_severity(line: str) -> str:
    line_lower = line.lower()
    for severity, patterns in SEVERITY_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, line_lower):
                return severity
    return "INFO"

def parse_nikto_output(raw_output: str) -> list:
    findings = []
    seen = set()

    for line in raw_output.splitlines():
        line = line.strip()

        if not line or not line.startswith(("+", "-")):
            continue

        clean = re.sub(r"^[+\-]\s*", "", line).strip()
        if len(clean) < 10:
            continue

        key = clean[:80].lower()
        if key in seen:
            continue
        seen.add(key)

        findings.append({
            "severity": classify_severity(clean),
            "description": clean,
        })

    return findings


# ── MAIN FIXED FUNCTION ─────────────────────────────────────────

async def run_nikto(scan_id: str):
    entry = scan_store.get(scan_id)

    if not entry:
        logger.error(f"[{scan_id}] Scan not found")
        return

    target_url = entry["target_url"]
    parsed = urlparse(target_url)
    safe_host = f"{parsed.scheme}://{parsed.netloc}"

    logger.info(f"[{scan_id}] Starting SAFE Nikto scan → {safe_host}")

    # ✅ Base command
    cmd = [
        "nikto",
        "-h", safe_host,
        "-nointeractive",
        "-Format", "txt",
        "-timeout", "10",
    ]

    # 🔥 CRITICAL: Prevent DDoS behavior
    if SAFE_MODE:
        cmd += [
            "-Tuning", "123",     # limited checks
            "-Pause", "2",        # delay between requests
        ]

    logger.info(f"[{scan_id}] Command: {' '.join(cmd)}")

    # ✅ Update status early
    scan_store[scan_id].update({
        "status": "running",
        "started_at": datetime.utcnow().isoformat(),
        "nikto_output": "",
    })

    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )

        output = ""

        # ✅ STREAMING OUTPUT FIX
        while True:
            line = process.stdout.readline()

            if not line and process.poll() is not None:
                break

            if line:
                output += line

                # Limit output size
                output = output[:MAX_OUTPUT_CHARS]

                # 🔥 LIVE UPDATE (fixes frontend freeze)
                scan_store[scan_id]["nikto_output"] = output

        process.wait(timeout=NIKTO_TIMEOUT_SECONDS)

        logger.info(f"[{scan_id}] Nikto finished")

        parsed_results = parse_nikto_output(output)

        scan_store[scan_id].update({
            "status": "completed",
            "parsed_results": parsed_results,
            "completed_at": datetime.utcnow().isoformat(),
        })

    except subprocess.TimeoutExpired:
        logger.error(f"[{scan_id}] Timeout")

        process.kill()

        scan_store[scan_id].update({
            "status": "error",
            "nikto_output": "Scan timed out",
            "completed_at": datetime.utcnow().isoformat(),
        })

    except FileNotFoundError:
        logger.error(f"[{scan_id}] Nikto not installed")

        scan_store[scan_id].update({
            "status": "error",
            "nikto_output": "Nikto not installed",
            "completed_at": datetime.utcnow().isoformat(),
        })

    except Exception as e:
        logger.error(f"[{scan_id}] Error: {e}")

        scan_store[scan_id].update({
            "status": "error",
            "nikto_output": str(e),
            "completed_at": datetime.utcnow().isoformat(),
        })