"""
Status Router — /scan/status/{scan_id} and /scan/confirm
Handles human-in-the-loop confirmation before running Nikto.
"""

import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from services.nikto_service import run_nikto
from services.scan_store import scan_store
from utils.logger import setup_logger

logger = setup_logger("status_router")
router = APIRouter()


# ── Models ────────────────────────────────────────────────────────────────────

class ConfirmRequest(BaseModel):
    scan_id: str
    confirmed: bool  # True = run Nikto, False = skip


class StatusResponse(BaseModel):
    scan_id: str
    status: str
    domain: str
    ip_address: str
    ai_assessment: str
    message: str


# ── GET /scan/status/{scan_id} ────────────────────────────────────────────────

@router.get("/status/{scan_id}", response_model=StatusResponse)
async def get_scan_status(scan_id: str):
    """Poll this endpoint to get current scan status."""
    entry = scan_store.get(scan_id)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Scan ID '{scan_id}' not found.")

    messages = {
        "awaiting_confirmation": "Waiting for user to confirm Nikto scan.",
        "scanning":              "Nikto scan in progress... this may take 1–5 minutes.",
        "completed":             "Scan completed successfully.",
        "skipped":               "Nikto scan was skipped by user.",
        "error":                 "An error occurred during scanning.",
    }

    return StatusResponse(
        scan_id=scan_id,
        status=entry["status"],
        domain=entry["domain"],
        ip_address=entry["ip_address"],
        ai_assessment=entry["ai_assessment"],
        message=messages.get(entry["status"], "Unknown status."),
    )


# ── POST /scan/confirm ────────────────────────────────────────────────────────

@router.post("/confirm")
async def confirm_scan(req: ConfirmRequest, background_tasks: BackgroundTasks):
    """
    Human-in-the-loop gate. User explicitly approves or declines Nikto scan.
    If confirmed=True, Nikto runs as a background task.
    """
    entry = scan_store.get(req.scan_id)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Scan ID '{req.scan_id}' not found.")

    if entry["status"] != "awaiting_confirmation":
        raise HTTPException(
            status_code=400,
            detail=f"Scan is not awaiting confirmation. Current status: {entry['status']}"
        )

    if not req.confirmed:
        scan_store[req.scan_id]["status"] = "skipped"
        logger.info(f"[{req.scan_id}] User declined Nikto scan.")
        return {"message": "Nikto scan skipped by user.", "status": "skipped"}

    # User confirmed — kick off Nikto in background
    scan_store[req.scan_id]["status"] = "scanning"
    logger.info(f"[{req.scan_id}] User confirmed. Starting Nikto scan in background.")
    background_tasks.add_task(run_nikto, req.scan_id)

    return {
        "message": "Nikto scan started. Poll /scan/status/{scan_id} for updates.",
        "status": "scanning",
        "scan_id": req.scan_id,
    }
