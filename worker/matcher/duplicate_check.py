import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db.client import execute_query, execute_write


def check_duplicate(tenant_id: str, invoice_id: str) -> bool:
    """
    Checks if another invoice already exists with the same invoice_number,
    vendor_name, and total_amount (within 1%) for this tenant.

    If a duplicate is found, writes a match_result row with status='duplicate'
    and returns True. The caller should stop processing this invoice.

    Why run this first?
        If we try to match a duplicate invoice against POs, we'd get false
        matches. Duplicates must be caught and flagged before any other matching.

    Args:
        tenant_id:  UUID of the tenant.
        invoice_id: UUID of the invoice we are checking.

    Returns:
        True if a duplicate was found and recorded, False otherwise.
    """
    # Fetch the invoice we're checking
    invoices = execute_query(
        "SELECT * FROM invoices WHERE id = %s AND tenant_id = %s",
        (invoice_id, tenant_id)
    )
    if not invoices:
        return False

    invoice = invoices[0]

    # Look for another invoice (not itself) with same number and vendor
    duplicates = execute_query(
        """
        SELECT id, total_amount
        FROM invoices
        WHERE tenant_id = %s
          AND id != %s
          AND invoice_number = %s
          AND vendor_name = %s
        """,
        (tenant_id, invoice_id, invoice["invoice_number"], invoice["vendor_name"])
    )

    for dup in duplicates:
        # Check amount within 1% tolerance
        if invoice["total_amount"] and dup["total_amount"]:
            diff_pct = abs(
                float(invoice["total_amount"]) - float(dup["total_amount"])
            ) / float(invoice["total_amount"])

            if diff_pct <= 0.01:
                # It's a duplicate — record it
                execute_write(
                    """
                    INSERT INTO match_results (
                        tenant_id, invoice_id, match_status, match_type, amount_difference
                    ) VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        tenant_id,
                        invoice_id,
                        "duplicate",
                        "invoice_to_po",
                        float(invoice["total_amount"]) - float(dup["total_amount"])
                    )
                )
                return True

    return False
