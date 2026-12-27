"""
Quick test to verify GPT-4o extraction works correctly.
Run this directly: python3 extractor/test_extraction.py
"""
import json
from gpt_extractor import extract_invoice_from_text

# A sample Indian invoice in plain text format
# In production this text would come from a PDF parser
SAMPLE_INVOICE = """
TAX INVOICE

Sharma Traders Pvt Ltd
123, Industrial Area, Phase 2
Ludhiana, Punjab - 141003
GSTIN: 03AABCS1429B1ZB

Invoice Number: INV-2847
Invoice Date: 15-Nov-2024
Due Date: 15-Dec-2024

Bill To:
Ravi Electronics Ltd
45, MG Road, Bangalore - 560001
GSTIN: 29AABCR5678D1ZC

Description               Qty    Unit Price    Amount
--------------------------------------------------------
Industrial Motor 5HP       2      45,000.00    90,000.00
Control Panel Assembly     1      22,000.00    22,000.00
Wiring Accessories         5       1,600.00     8,000.00
--------------------------------------------------------
Subtotal                                      1,20,000.00
GST 18%                                          21,600.00
--------------------------------------------------------
Total Amount                                  1,41,600.00

Bank Details:
Account: 1234567890
IFSC: HDFC0001234
"""

if __name__ == "__main__":
    print("Sending invoice to GPT-4o for extraction...\n")
    result = extract_invoice_from_text(SAMPLE_INVOICE)

    print("Extracted data:")
    print(json.dumps(result, indent=2))

    # Basic checks
    print("\n--- Verification ---")
    print(f"Invoice number : {result.get('invoice_number')}")
    print(f"Vendor name    : {result.get('vendor_name')}")
    print(f"Total amount   : {result.get('total_amount')}")
    print(f"Tax amount     : {result.get('tax_amount')}")
    print(f"Line items     : {len(result.get('line_items') or [])} found")
