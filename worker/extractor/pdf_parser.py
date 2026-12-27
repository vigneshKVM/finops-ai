import pymupdf as fitz  # pymupdf is the modern import name
import base64
import os


def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Reads a PDF file and returns all its text as a single string.

    Args:
        pdf_path: Absolute or relative path to the PDF file.

    Returns:
        The full text content of the PDF.

    How it works:
        A PDF is made up of pages. pymupdf opens the file, loops through
        each page, extracts the text from that page, and we join them
        together with newlines.
    """
    doc = fitz.open(pdf_path)
    full_text = ""

    for page_number in range(len(doc)):
        page = doc[page_number]
        page_text = page.get_text()
        full_text += f"\n--- Page {page_number + 1} ---\n{page_text}"

    doc.close()
    return full_text.strip()


def pdf_to_images_base64(pdf_path: str, dpi: int = 150) -> list[str]:
    """
    Converts each page of a PDF to a base64-encoded JPEG image.
    Used as fallback when the PDF has no text layer (scanned documents).

    Args:
        pdf_path: Path to the PDF file.
        dpi:      Resolution to render the page at. 150 is good balance of
                  quality vs file size. Higher = better quality, larger file.

    Returns:
        A list of base64 strings, one per page.

    Why base64?
        GPT-4o vision API accepts images as base64-encoded strings inside
        a JSON payload. We can't send raw binary bytes in JSON.
    """
    doc = fitz.open(pdf_path)
    images_base64 = []

    for page_number in range(len(doc)):
        page = doc[page_number]

        # Render the page as a pixel map (like taking a screenshot of the page)
        # Matrix(dpi/72, dpi/72) sets the zoom level — 72 is the default PDF DPI
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)

        # Convert pixel map to JPEG bytes
        img_bytes = pix.tobytes("jpeg")

        # Encode bytes to base64 string
        img_base64 = base64.b64encode(img_bytes).decode("utf-8")
        images_base64.append(img_base64)

    doc.close()
    return images_base64


def has_text_layer(pdf_path: str) -> bool:
    """
    Checks whether a PDF has a text layer (digital PDF) or is image-only (scanned).

    A scanned PDF contains images of pages with no selectable text.
    extract_text_from_pdf() on a scanned PDF returns mostly empty strings.
    In that case we fall back to GPT-4o vision on the page images.

    Returns True if the PDF has extractable text, False if it is image-only.
    """
    doc = fitz.open(pdf_path)
    total_chars = 0

    for page in doc:
        total_chars += len(page.get_text().strip())

    doc.close()

    # If the entire document has fewer than 50 characters, treat it as image-only
    return total_chars > 50
