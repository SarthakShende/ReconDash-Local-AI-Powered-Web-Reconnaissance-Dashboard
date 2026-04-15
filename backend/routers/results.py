"""
Results Router — /scan/result/{scan_id} and /scan/history
Returns parsed Nikto results with severity classification.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List

from services.scan_store import scan_store
from utils.logger import setup_logger

logger = setup_logger("results_router")
router = APIRouter()


# ── Models ────────────────────────────────────────────────────────────────────

class Finding(BaseModel):
    severity: str        # HIGH / MEDIUM / LOW / INFO
    category: str
    description: str
    reference: Optional[str] = None


class ScanResult(BaseModel):
    scan_id: str
    status: str
    target_url: str
    domain: str
    ip_address: str
    ai_assessment: str
    findings: List[Finding]
    raw_output: Optional[str]
    summary: Optional[str]
    created_at: str
    completed_at: Optional[str]


class HistoryItem(BaseModel):
    scan_id: str
    target_url: str
    domain: str
    status: str
    created_at: str
    finding_count: int


# ── GET /scan/result/{scan_id} ────────────────────────────────────────────────

@router.get("/result/{scan_id}", response_model=ScanResult)
async def get_result(scan_id: str):
    """Return full parsed results for a completed scan."""
    entry = scan_store.get(scan_id)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Scan ID '{scan_id}' not found.")

    findings = entry.get("parsed_results") or []

    # Build a plain-English summary
    if entry["status"] == "completed":
        highs   = sum(1 for f in findings if f.get("severity") == "HIGH")
        mediums = sum(1 for f in findings if f.get("severity") == "MEDIUM")
        lows    = sum(1 for f in findings if f.get("severity") == "LOW")
        summary = (
            f"Scan completed. Found {len(findings)} issue(s): "
            f"{highs} HIGH, {mediums} MEDIUM, {lows} LOW."
        )
    elif entry["status"] == "skipped":
        summary = "Nikto scan was skipped. No vulnerability data available."
    elif entry["status"] == "scanning":
        summary = "Scan still in progress."
    elif entry["status"] == "error":
        summary = "Scan encountered an error. Check logs for details."
    else:
        summary = "Awaiting user confirmation."

    return ScanResult(
        scan_id=scan_id,
        status=entry["status"],
        target_url=entry["target_url"],
        domain=entry["domain"],
        ip_address=entry["ip_address"],
        ai_assessment=entry["ai_assessment"],
        findings=[Finding(**f) for f in findings],
        raw_output=entry.get("nikto_output"),
        summary=summary,
        created_at=entry["created_at"],
        completed_at=entry.get("completed_at"),
    )


# ── GET /scan/history ─────────────────────────────────────────────────────────

@router.get("/history", response_model=List[HistoryItem])
async def get_history():
    """Return list of all scans (newest first)."""
    items = []
    for sid, entry in scan_store.items():
        findings = entry.get("parsed_results") or []
        items.append(HistoryItem(
            scan_id=sid,
            target_url=entry["target_url"],
            domain=entry["domain"],
            status=entry["status"],
            created_at=entry["created_at"],
            finding_count=len(findings),
        ))
    # Sort newest first
    items.sort(key=lambda x: x.created_at, reverse=True)
    return items
