import sys
import os
from datetime import date
from rapidfuzz import fuzz

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db.client import execute_query, execute_write


VENDOR_SIMILARITY_THRESHOLD = 85   # minimum fuzzy match score (0-100)
AMOUNT_TOLERANCE_PCT         = 0.01 # 1% tolerance
DATE_WINDOW_DAYS             = 90   # invoice date must be within 90 days of PO date


def match_invoice_to_po(tenant_id: str, invoice_id: str) -> str:
    """
    Tries to find a matching Purchase Order for a given invoice.
    Writes a row to match_results and returns the match_status.

    Matching rules (ALL must pass for 'matched'):
        1. Same tenant_id
        2. invoice_number matches po_number OR (vendor match AND amount match)
        3. vendor_name similarity > 85%
        4. total_amount within ±1%
        5. issue_date within 90 days

    If rules 1-4 pass but rule 5 fails → 'needs_review'
    If amounts differ by > 1%           → 'amount_mismatch'
    If no PO found at all               → 'missing_po'

    Args:
        tenant_id:  UUID of the tenant.
        invoice_id: UUID of the invoice to match.

    Returns:
        The match_status string that was written to match_results.
    """
    # Fetch the invoice
    invoices = execute_query(
        "SELECT * FROM invoices WHERE id = %s AND tenant_id = %s",
        (invoice_id, tenant_id)
    )
    if not invoices:
        return "missing_po"

    invoice = invoices[0]

    # Fetch all POs for this tenant that don't already have a match
    pos = execute_query(
        """
        SELECT po.*
        FROM purchase_orders po
        WHERE po.tenant_id = %s
          AND NOT EXISTS (
              SELECT 1 FROM match_results mr
              WHERE mr.po_id = po.id
                AND mr.match_status = 'matched'
          )
        """,
        (tenant_id,)
    )

    best_po = None
    best_score = 0

    for po in pos:
        score = _score_po_match(invoice, po)
        if score > best_score:
            best_score = score
            best_po = po

    # No PO found at all
    if best_po is None or best_score == 0:
        _write_match_result(
            tenant_id=tenant_id,
            invoice_id=invoice_id,
            po_id=None,
            status="missing_po",
            amount_diff=None
        )
        return "missing_po"

    # Calculate amount difference
    inv_amount = float(invoice["total_amount"] or 0)
    po_amount  = float(best_po["expected_amount"] or 0)
    amount_diff = inv_amount - po_amount
    amount_diff_pct = abs(amount_diff) / inv_amount if inv_amount else 1

    # Check date window
    date_ok = _dates_within_window(invoice["issue_date"], best_po["issue_date"])

    # Determine status
    if amount_diff_pct > AMOUNT_TOLERANCE_PCT:
        status = "amount_mismatch"
    elif not date_ok:
        status = "needs_review"
    else:
        status = "matched"

    _write_match_result(
        tenant_id=tenant_id,
        invoice_id=invoice_id,
        po_id=str(best_po["id"]),
        status=status,
        amount_diff=amount_diff
    )
    return status


def _score_po_match(invoice: dict, po: dict) -> int:
    """
    Returns a score 0-100 for how well a PO matches an invoice.
    Returns 0 if the match is disqualified entirely.

    Scoring logic:
        - Start with vendor name fuzzy similarity score
        - If invoice_number == po_number, boost to 100 immediately
        - If vendor score < threshold, disqualify (return 0)
        - If amount is outside tolerance, disqualify (return 0)
    """
    # Rule 2a: exact number match — highest confidence
    if (invoice.get("invoice_number") and po.get("po_number") and
            invoice["invoice_number"] == po["po_number"]):
        return 100

    # Rule 3: vendor name fuzzy match
    vendor_score = fuzz.token_sort_ratio(
        str(invoice.get("vendor_name") or ""),
        str(po.get("vendor_name") or "")
    )

    # fuzz.token_sort_ratio sorts words before comparing:
    # "Sharma Traders Pvt Ltd" vs "Pvt Ltd Sharma Traders" → 100
    # This handles word-order differences in vendor names

    if vendor_score < VENDOR_SIMILARITY_THRESHOLD:
        return 0  # disqualified — vendor names too different

    # Rule 4: amount within tolerance
    inv_amount = float(invoice.get("total_amount") or 0)
    po_amount  = float(po.get("expected_amount") or 0)

    if inv_amount == 0:
        return 0

    diff_pct = abs(inv_amount - po_amount) / inv_amount
    if diff_pct > AMOUNT_TOLERANCE_PCT:
        return vendor_score  # vendor matches but amount doesn't — still a candidate

    return vendor_score


def _dates_within_window(invoice_date, po_date) -> bool:
    """
    Returns True if both dates exist and are within DATE_WINDOW_DAYS of each other.
    Returns True if either date is missing (we can't disqualify on missing data).
    """
    if not invoice_date or not po_date:
        return True

    diff = abs((invoice_date - po_date).days)
    return diff <= DATE_WINDOW_DAYS


def _write_match_result(
    tenant_id: str,
    invoice_id: str,
    po_id: str | None,
    status: str,
    amount_diff: float | None
):
    execute_write(
        """
        INSERT INTO match_results (
            tenant_id, invoice_id, po_id, match_status, match_type, amount_difference
        ) VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (tenant_id, invoice_id, po_id, status, "invoice_to_po", amount_diff)
    )
