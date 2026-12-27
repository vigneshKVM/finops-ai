import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db.client import execute_write, execute_query


def save_invoice(
    tenant_id: str,
    job_id: str,
    s3_key: str,
    extracted: dict
) -> str:
    """
    Inserts an extracted invoice into the invoices table.

    Args:
        tenant_id:  UUID of the tenant this invoice belongs to.
        job_id:     UUID of the upload job that produced this invoice.
        s3_key:     The S3 path where the original document is stored.
        extracted:  The dict returned by extract_document().

    Returns:
        The UUID of the newly created invoice row.

    Why RETURNING id?
        INSERT normally returns nothing. Adding RETURNING id tells Postgres
        to send back the generated UUID so we can use it in the next step
        (linking to match_results).

    Why json.dumps() for line_items and extraction_raw?
        Postgres JSONB columns expect a JSON string, not a Python dict.
        json.dumps() converts a Python dict → JSON string.
        psycopg2 then passes that string safely into the query.
    """
    # Separate the internal metadata key from the actual extracted fields
    extraction_method = extracted.pop("_extraction_method", "unknown")

    # Store the full extracted output for audit purposes
    extraction_raw = {
        "method": extraction_method,
        "raw": extracted
    }

    rows = execute_write(
        """
        INSERT INTO invoices (
            tenant_id,
            job_id,
            s3_key,
            invoice_number,
            vendor_name,
            vendor_gstin,
            issue_date,
            due_date,
            subtotal,
            tax_amount,
            total_amount,
            currency,
            line_items,
            extraction_confidence,
            extraction_raw
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        RETURNING id
        """,
        (
            tenant_id,
            job_id,
            s3_key,
            extracted.get("invoice_number"),
            extracted.get("vendor_name"),
            extracted.get("vendor_gstin"),
            extracted.get("issue_date"),
            extracted.get("due_date"),
            extracted.get("subtotal"),
            extracted.get("tax_amount"),
            extracted.get("total_amount"),
            extracted.get("currency", "INR"),
            json.dumps(extracted.get("line_items")),
            None,                                    # confidence score — not calculated yet
            json.dumps(extraction_raw),
        )
    )

    invoice_id = rows[0]["id"]
    return str(invoice_id)


def get_invoices_for_tenant(tenant_id: str) -> list:
    """
    Fetches all invoices for a tenant, ordered by creation date.
    """
    return execute_query(
        """
        SELECT
            id,
            invoice_number,
            vendor_name,
            vendor_gstin,
            issue_date,
            due_date,
            total_amount,
            currency,
            created_at
        FROM invoices
        WHERE tenant_id = %s
        ORDER BY created_at DESC
        """,
        (tenant_id,)
    )
