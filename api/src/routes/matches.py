import os
import sys
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db import execute_query, execute_write
from middleware.auth import get_current_user
from models.matches import MatchResultResponse, ResolveMatchRequest

router = APIRouter(prefix="/matches", tags=["matches"])


@router.get("", response_model=list[MatchResultResponse])
def list_matches(
    status: Optional[str] = Query(None, description="Filter by match_status"),
    user=Depends(get_current_user)
):
    """
    Returns all match results for this tenant.
    Optionally filter by status: matched | amount_mismatch | missing_po | missing_payment | duplicate | needs_review

    Query parameter example: GET /matches?status=amount_mismatch
    """
    tenant_id = user["tenant_id"]

    if status:
        rows = execute_query(
            """
            SELECT
                mr.id, mr.match_status, mr.match_type, mr.amount_difference,
                mr.ai_explanation, mr.reviewed_at, mr.resolution_note, mr.created_at,
                i.invoice_number, i.vendor_name, i.total_amount,
                po.po_number
            FROM match_results mr
            LEFT JOIN invoices i ON i.id = mr.invoice_id
            LEFT JOIN purchase_orders po ON po.id = mr.po_id
            WHERE mr.tenant_id = %s AND mr.match_status = %s
            ORDER BY mr.created_at DESC
            """,
            (tenant_id, status)
        )
    else:
        rows = execute_query(
            """
            SELECT
                mr.id, mr.match_status, mr.match_type, mr.amount_difference,
                mr.ai_explanation, mr.reviewed_at, mr.resolution_note, mr.created_at,
                i.invoice_number, i.vendor_name, i.total_amount,
                po.po_number
            FROM match_results mr
            LEFT JOIN invoices i ON i.id = mr.invoice_id
            LEFT JOIN purchase_orders po ON po.id = mr.po_id
            WHERE mr.tenant_id = %s
            ORDER BY mr.created_at DESC
            """,
            (tenant_id,)
        )

    return rows


@router.get("/summary")
def get_summary(user=Depends(get_current_user)):
    """
    Returns counts by status — used by the dashboard summary cards.
    Example response: {"matched": 42, "amount_mismatch": 3, "missing_po": 1, ...}
    """
    tenant_id = user["tenant_id"]

    rows = execute_query(
        """
        SELECT match_status, COUNT(*) as count
        FROM match_results
        WHERE tenant_id = %s
        GROUP BY match_status
        """,
        (tenant_id,)
    )

    # Convert list of rows to a flat dict
    summary = {row["match_status"]: row["count"] for row in rows}
    return summary


@router.get("/{match_id}", response_model=MatchResultResponse)
def get_match(match_id: str, user=Depends(get_current_user)):
    """Returns a single match result with full context."""
    rows = execute_query(
        """
        SELECT
            mr.id, mr.match_status, mr.match_type, mr.amount_difference,
            mr.ai_explanation, mr.reviewed_at, mr.resolution_note, mr.created_at,
            i.invoice_number, i.vendor_name, i.total_amount,
            po.po_number
        FROM match_results mr
        LEFT JOIN invoices i ON i.id = mr.invoice_id
        LEFT JOIN purchase_orders po ON po.id = mr.po_id
        WHERE mr.id = %s AND mr.tenant_id = %s
        """,
        (match_id, user["tenant_id"])
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Match not found")
    return rows[0]


@router.patch("/{match_id}/resolve")
def resolve_match(match_id: str, body: ResolveMatchRequest, user=Depends(get_current_user)):
    """
    Marks a mismatch as resolved and records a resolution note.
    Called when a finance team member investigates and decides what happened.
    """
    rows = execute_query(
        "SELECT id FROM match_results WHERE id = %s AND tenant_id = %s",
        (match_id, user["tenant_id"])
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Match not found")

    execute_write(
        """
        UPDATE match_results
        SET resolution_note = %s, reviewed_by = %s, reviewed_at = %s
        WHERE id = %s AND tenant_id = %s
        """,
        (body.resolution_note, user["user_id"], datetime.utcnow(), match_id, user["tenant_id"])
    )
    return {"status": "resolved"}
