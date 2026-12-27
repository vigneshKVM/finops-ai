import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from openai import OpenAI
from dotenv import load_dotenv
from db.client import execute_query, execute_write

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

EXPLANATION_PROMPT = """
You are a finance operations assistant helping a business reconcile their financial documents.

Given the details below, write 2-4 sentences explaining:
1. What specific discrepancy was found
2. What the most likely cause is
3. What the finance team should check or do next

Be specific about amounts and dates. Do not speculate beyond the data provided.
Do not suggest the data is wrong — only explain what to verify.
Write in plain English, no bullet points, no headers.
"""


def explain_mismatch(match_result_id: str, tenant_id: str) -> str:
    """
    Fetches a match_result row, builds context from the linked documents,
    calls GPT-4o for a plain-English explanation, and saves it back to the row.

    Args:
        match_result_id: UUID of the match_results row to explain.
        tenant_id:       UUID of the tenant (for security — always filter by tenant).

    Returns:
        The generated explanation string.
    """
    # Fetch the match result
    results = execute_query(
        """
        SELECT mr.*,
               i.invoice_number, i.vendor_name, i.issue_date, i.due_date,
               i.total_amount as invoice_amount,
               po.po_number, po.vendor_name as po_vendor, po.expected_amount,
               bt.transaction_date, bt.credit_amount, bt.reference_number
        FROM match_results mr
        LEFT JOIN invoices i        ON i.id  = mr.invoice_id
        LEFT JOIN purchase_orders po ON po.id = mr.po_id
        LEFT JOIN bank_transactions bt ON bt.id = mr.bank_transaction_id
        WHERE mr.id = %s AND mr.tenant_id = %s
        """,
        (match_result_id, tenant_id)
    )

    if not results:
        return "Match result not found."

    r = results[0]

    # Build a human-readable context string from the data
    context = f"""
Match Status: {r['match_status']}
Amount Difference: {r['amount_difference']}

Invoice:
  Number   : {r['invoice_number']}
  Vendor   : {r['vendor_name']}
  Date     : {r['issue_date']}
  Due Date : {r['due_date']}
  Amount   : {r['invoice_amount']}

Purchase Order:
  PO Number: {r['po_number']}
  Vendor   : {r['po_vendor']}
  Amount   : {r['expected_amount']}

Bank Transaction:
  Date     : {r['transaction_date']}
  Amount   : {r['credit_amount']}
  Reference: {r['reference_number']}
"""

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": EXPLANATION_PROMPT},
            {"role": "user",   "content": context}
        ],
        temperature=0.3,  # small amount of variation is fine for explanations
        max_tokens=200,
    )

    explanation = response.choices[0].message.content.strip()

    # Save the explanation back to the match_results row
    execute_write(
        """
        UPDATE match_results
        SET ai_explanation = %s, ai_explanation_at = %s
        WHERE id = %s AND tenant_id = %s
        """,
        (explanation, datetime.utcnow(), match_result_id, tenant_id)
    )

    return explanation


def explain_all_mismatches(tenant_id: str) -> int:
    """
    Finds all unresolved mismatches for a tenant that don't yet have an
    AI explanation, generates one for each, and returns the count processed.

    Called after the matching engine finishes a job.
    """
    mismatches = execute_query(
        """
        SELECT id FROM match_results
        WHERE tenant_id = %s
          AND match_status != 'matched'
          AND ai_explanation IS NULL
        """,
        (tenant_id,)
    )

    count = 0
    for row in mismatches:
        explain_mismatch(str(row["id"]), tenant_id)
        count += 1

    return count
