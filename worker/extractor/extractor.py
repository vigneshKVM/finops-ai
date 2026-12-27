from extractor.pdf_parser import extract_text_from_pdf, pdf_to_images_base64, has_text_layer
from extractor.gpt_extractor import extract_invoice_from_text, extract_invoice_from_image


def extract_document(file_path: str, doc_type: str = "invoice") -> dict:
    """
    Main entry point for document extraction.
    Decides whether to use text extraction or image extraction based on the PDF.

    Args:
        file_path: Path to the PDF or image file.
        doc_type:  Type of document — "invoice", "purchase_order", "bank_statement"
                   (currently all use the same invoice prompt; we'll extend later)

    Returns:
        A dict with the extracted fields plus metadata about the extraction.

    Decision flow:
        1. If the file is an image (jpg/png) → send directly to GPT-4o vision
        2. If the file is a PDF with a text layer → extract text, send to GPT-4o text
        3. If the file is a scanned PDF (no text layer) → render to images, send to GPT-4o vision
    """
    file_ext = file_path.lower().split(".")[-1]

    # --- Image files: send directly to GPT-4o vision ---
    if file_ext in ("jpg", "jpeg", "png"):
        import base64
        with open(file_path, "rb") as f:
            image_base64 = base64.b64encode(f.read()).decode("utf-8")
        mime_type = "image/png" if file_ext == "png" else "image/jpeg"
        extracted = extract_invoice_from_image(image_base64, mime_type)
        extraction_method = "gpt_vision_image"

    # --- PDF with text layer: extract text, send to GPT-4o text ---
    elif file_ext == "pdf" and has_text_layer(file_path):
        text = extract_text_from_pdf(file_path)
        extracted = extract_invoice_from_text(text)
        extraction_method = "gpt_text"

    # --- Scanned PDF: render pages to images, send to GPT-4o vision ---
    else:
        images = pdf_to_images_base64(file_path)
        # Use the first page only for now — most invoices fit on one page
        extracted = extract_invoice_from_image(images[0])
        extraction_method = "gpt_vision_pdf"

    # Default currency to INR if not found in document
    if not extracted.get("currency"):
        extracted["currency"] = "INR"

    # Add metadata about how extraction was done (stored in extraction_raw in DB)
    extracted["_extraction_method"] = extraction_method

    return extracted
