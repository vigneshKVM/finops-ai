import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# Create the OpenAI client once — reused for every call
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# ---------------------------------------------------------------------------
# Extraction prompt
# Stored here as a constant, not hardcoded inside the function.
# This makes it easy to find, edit, and version-control the prompt separately.
# ---------------------------------------------------------------------------
INVOICE_EXTRACTION_PROMPT = """
You are a financial document extraction assistant.
Extract the following fields from this invoice document text.
Return ONLY valid JSON matching the schema below.
If a field is not found in the document, return null for that field.
Do not guess or infer amounts — only extract what is explicitly stated.
Do not calculate totals — only extract values that appear in the document.

Schema:
{
  "invoice_number": "string or null",
  "vendor_name": "string or null",
  "vendor_gstin": "string or null",
  "issue_date": "YYYY-MM-DD or null",
  "due_date": "YYYY-MM-DD or null",
  "subtotal": "number or null",
  "tax_amount": "number or null",
  "total_amount": "number or null",
  "currency": "string or null",
  "line_items": [
    {
      "description": "string",
      "quantity": "number",
      "unit_price": "number",
      "amount": "number"
    }
  ] or null
}
"""


def extract_invoice_from_text(document_text: str) -> dict:
    """
    Sends raw document text to GPT-4o and returns structured invoice data.

    Args:
        document_text: The raw text content of the invoice document.

    Returns:
        A dict matching the invoice schema, with null for missing fields.

    How this works:
        We send two messages to GPT-4o:
        1. "system" message — tells GPT-4o its role and the rules it must follow
        2. "user" message — the actual document text to extract from

        response_format={"type": "json_object"} forces GPT-4o to always return
        valid JSON. Without this, it might add explanation text around the JSON
        which would break json.loads().
    """
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": INVOICE_EXTRACTION_PROMPT
            },
            {
                "role": "user",
                "content": f"Extract invoice data from this document:\n\n{document_text}"
            }
        ],
        response_format={"type": "json_object"},
        temperature=0,  # 0 = deterministic output, no creativity needed for extraction
    )

    # response.choices[0].message.content is a JSON string
    # json.loads() converts it to a Python dict
    raw_json = response.choices[0].message.content
    extracted = json.loads(raw_json)

    return extracted


def extract_invoice_from_image(image_base64: str, mime_type: str = "image/jpeg") -> dict:
    """
    Sends a base64-encoded image to GPT-4o vision and returns structured invoice data.
    Used when the document is an image (JPG, PNG) rather than text.

    Args:
        image_base64: The image file contents encoded as a base64 string.
        mime_type:    The image format — "image/jpeg" or "image/png".

    Returns:
        A dict matching the invoice schema.

    How base64 works:
        Images are binary files. APIs communicate over text (HTTP).
        Base64 encodes binary data as a text string so it can be sent in a JSON payload.
        GPT-4o decodes it back to an image on its end.
    """
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": INVOICE_EXTRACTION_PROMPT
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Extract invoice data from this document image:"
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{image_base64}"
                        }
                    }
                ]
            }
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )

    raw_json = response.choices[0].message.content
    extracted = json.loads(raw_json)

    return extracted
