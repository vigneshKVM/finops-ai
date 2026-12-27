import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db.client import execute_query, execute_write


AMOUNT_TOLERANCE_PCT = 0.01  # 1%
DATE_WINDOW_DAYS     = 30    # bank transaction within 30 days of invoice due_date


def match_po_to_bank(tenant_id: str, po_id: str) -> str:
    """
    Tries to find a matching bank transaction for a given PO.
    Writes a row to match_results and returns the match_status.

    Matching rules:
        1. Same tenant_id
        2. bank credit_amount matches PO expected_amount within ±1%
        3. bank reference_number contains the PO number or invoice number (substring)
        4. transaction_date within 30 days of invoice due_date

    If reference doesn't match but amount and date do → 'needs_review'
    If no bank transaction found                      → 'missing_payment'

    Args:
        tenant_id: UUID of the tenant.
        po_id:     UUID of the purchase order to match.

    Returns:
        The match_status string written to match_results.
    """
    # Fetch the PO
    pos = execute_query(
        "SELECT * FROM purchase_orders WHERE id = %s AND tenant_id = %s",
        (po_id, tenant_id)
    )
    if not pos:
        return "missing_payment"

    po = pos[0]

    # Find the invoice linked to this PO via match_results
    links = execute_query(
        """
        SELECT i.invoice_number, i.due_date
        FROM match_results mr
        JOIN invoices i ON i.id = mr.invoice_id
        WHERE mr.po_id = %s AND mr.tenant_id = %s
        LIMIT 1
        """,
        (po_id, tenant_id)
    )
    invoice_number = links[0]["invoice_number"] if links else None
    due_date       = links[0]["due_date"] if links else None

    # Fetch bank transactions for this tenant not yet matched
    transactions = execute_query(
        """
        SELECT bt.*
        FROM bank_transactions bt
        WHERE bt.tenant_id = %s
          AND NOT EXISTS (
              SELECT 1 FROM match_results mr
              WHERE mr.bank_transaction_id = bt.id
                AND mr.match_status IN ('matched', 'needs_review')
          )
        """,
        (tenant_id,)
    )

    po_amount = float(po["expected_amount"] or 0)

    for txn in transactions:
        credit = float(txn["credit_amount"] or 0)

        # Rule 2: amount match within tolerance
        if po_amount == 0 or credit == 0:
            continue
        diff_pct = abs(credit - po_amount) / po_amount
        if diff_pct > AMOUNT_TOLERANCE_PCT:
            continue

        # Rule 4: date within window
        date_ok = _date_within_window(txn["transaction_date"], due_date)

        # Rule 3: reference number contains PO number or invoice number
        ref = str(txn.get("reference_number") or "").lower()
        po_num = str(po.get("po_number") or "").lower()
        inv_num = str(invoice_number or "").lower()
        ref_match = (po_num and po_num in ref) or (inv_num and inv_num in ref)

        if ref_match and date_ok:
            status = "matched"
        elif date_ok:
            status = "needs_review"
        else:
            continue

        _write_match_result(
            tenant_id=tenant_id,
            po_id=po_id,
            bank_transaction_id=str(txn["id"]),
            status=status,
            amount_diff=credit - po_amount
        )
        return status

    # No matching bank transaction found
    _write_match_result(
        tenant_id=tenant_id,
        po_id=po_id,
        bank_transaction_id=None,
        status="missing_payment",
        amount_diff=None
    )
    return "missing_payment"


def _date_within_window(txn_date, due_date) -> bool:
    if not txn_date or not due_date:
        return True
    diff = abs((txn_date - due_date).days)
    return diff <= DATE_WINDOW_DAYS


def _write_match_result(
    tenant_id: str,
    po_id: str,
    bank_transaction_id: str | None,
    status: str,
    amount_diff: float | None
):
    execute_write(
        """
        INSERT INTO match_results (
            tenant_id, po_id, bank_transaction_id, match_status, match_type, amount_difference
        ) VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (tenant_id, po_id, bank_transaction_id, status, "po_to_bank", amount_diff)
    )
