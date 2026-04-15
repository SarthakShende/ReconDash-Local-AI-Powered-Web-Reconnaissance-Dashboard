"""
Scan Store — shared in-memory state for active scans.

For production, replace with SQLite or Redis.
Structure per scan_id:
{
    "scan_id":        str,
    "target_url":     str,
    "domain":         str,
    "ip_address":     str,
    "ai_assessment":  str,
    "status":         "awaiting_confirmation" | "scanning" | "completed" | "skipped" | "error",
    "created_at":     ISO8601 str,
    "nikto_output":   str | None,
    "parsed_results": list[dict] | None,
    "completed_at":   ISO8601 str | None,
}
"""

from typing import Dict, Any

scan_store: Dict[str, Any] = {}
