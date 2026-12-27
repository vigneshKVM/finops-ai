"""
Worker entry point — polls SQS for jobs and processes them end-to-end.

Run this with: python3 main.py

What it does in a loop:
  1. Ask SQS "any messages?"
  2. If yes: extract documents → run matching → generate explanations
  3. Update the upload_job status in Postgres as it goes
  4. Delete the SQS message only after success
  5. If it crashes mid-job, the message reappears after 300s and retries
"""

import os
import sys
import json
import time
import logging
import boto3
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(__file__))

from db.client import execute_query, execute_write
from extractor.extractor import extract_document
from db.invoice_store import save_invoice
from matcher.duplicate_check import check_duplicate
from matcher.invoice_to_po import match_invoice_to_po
from matcher.po_to_bank import match_po_to_bank
from explainer.mismatch_explainer import explain_all_mismatches

# --- Logging setup ---
# logging is Python's built-in way to print structured messages with timestamps.
# It's better than print() for long-running processes because you can see
# exactly when each step happened.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger(__name__)

# --- AWS clients ---
sqs = boto3.client(
    "sqs",
    endpoint_url=os.getenv("AWS_ENDPOINT_URL"),
    region_name=os.getenv("AWS_DEFAULT_REGION"),
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
)

s3 = boto3.client(
    "s3",
    endpoint_url=os.getenv("AWS_ENDPOINT_URL"),
    region_name=os.getenv("AWS_DEFAULT_REGION"),
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
)

QUEUE_URL   = os.getenv("SQS_QUEUE_URL")
S3_BUCKET   = os.getenv("S3_BUCKET_NAME")
POLL_WAIT   = 20   # SQS long-polling: wait up to 20s for a message before returning empty
SLEEP_EMPTY = 5    # seconds to wait before polling again when queue is empty


def process_job(job_id: str, tenant_id: str):
    """
    Processes one upload job end-to-end:
      1. Fetch the job and its documents from the DB
      2. For each document: download from S3, extract, save to DB
      3. Run matching engine on all extracted invoices
      4. Generate AI explanations for all mismatches
      5. Mark the job as done

    Args:
        job_id:    UUID of the upload_jobs row to process.
        tenant_id: UUID of the tenant — passed through for every query.
    """
    log.info(f"Starting job {job_id}")

    # Mark job as 'processing'
    execute_write(
        "UPDATE upload_jobs SET status = 'processing' WHERE id = %s AND tenant_id = %s",
        (job_id, tenant_id)
    )

    try:
        # Fetch job details
        jobs = execute_query(
            "SELECT * FROM upload_jobs WHERE id = %s AND tenant_id = %s",
            (job_id, tenant_id)
        )
        if not jobs:
            log.error(f"Job {job_id} not found")
            return

        job = jobs[0]
        doc_type = job["doc_type"]

        # Fetch all S3 keys for this job
        # In production the API writes these to the DB when creating the job.
        # For now we query the relevant table based on doc_type.
        s3_keys = _get_s3_keys_for_job(job_id, tenant_id, doc_type)
        log.info(f"Job {job_id}: {len(s3_keys)} documents to process")

        processed = 0
        invoice_ids = []

        for s3_key in s3_keys:
            # Download file from S3 to a temp location
            local_path = f"/tmp/{s3_key.replace('/', '_')}"
            s3.download_file(S3_BUCKET, s3_key, local_path)
            log.info(f"Downloaded {s3_key}")

            # Extract structured data
            extracted = extract_document(local_path, doc_type)

            # Save to the correct table
            if doc_type == "invoice":
                doc_id = save_invoice(tenant_id, job_id, s3_key, extracted)
                invoice_ids.append(doc_id)

            # Update progress counter
            processed += 1
            execute_write(
                "UPDATE upload_jobs SET processed_docs = %s WHERE id = %s AND tenant_id = %s",
                (processed, job_id, tenant_id)
            )
            log.info(f"Job {job_id}: processed {processed}/{len(s3_keys)}")

            # Clean up temp file
            os.remove(local_path)

        # Run matching engine on all extracted invoices for this job
        if doc_type == "invoice" and invoice_ids:
            log.info(f"Job {job_id}: running matching engine on {len(invoice_ids)} invoices")
            for invoice_id in invoice_ids:
                is_dup = check_duplicate(tenant_id, invoice_id)
                if not is_dup:
                    match_invoice_to_po(tenant_id, invoice_id)

        # Generate AI explanations for all new mismatches
        explained = explain_all_mismatches(tenant_id)
        log.info(f"Job {job_id}: generated {explained} AI explanations")

        # Mark job as done
        execute_write(
            "UPDATE upload_jobs SET status = 'done', completed_at = %s WHERE id = %s AND tenant_id = %s",
            (datetime.utcnow(), job_id, tenant_id)
        )
        log.info(f"Job {job_id}: completed successfully")

    except Exception as e:
        log.error(f"Job {job_id} failed: {e}")
        execute_write(
            "UPDATE upload_jobs SET status = 'failed', error_message = %s WHERE id = %s AND tenant_id = %s",
            (str(e), job_id, tenant_id)
        )
        raise  # re-raise so the SQS message is NOT deleted and will retry


def _get_s3_keys_for_job(job_id: str, tenant_id: str, doc_type: str) -> list[str]:
    """
    Returns the list of S3 keys for documents belonging to this job.
    Queries the correct table based on doc_type.
    """
    table_map = {
        "invoice":          "invoices",
        "purchase_order":   "purchase_orders",
        "bank_statement":   "bank_transactions",
    }
    table = table_map.get(doc_type)
    if not table:
        return []

    # bank_transactions doesn't have s3_key — skip for now
    if table == "bank_transactions":
        return []

    rows = execute_query(
        f"SELECT s3_key FROM {table} WHERE job_id = %s AND tenant_id = %s",
        (job_id, tenant_id)
    )
    return [r["s3_key"] for r in rows]


def poll_loop():
    """
    Main polling loop. Runs forever until the process is stopped (Ctrl+C).

    SQS long-polling (WaitTimeSeconds=20):
        Instead of asking "any messages?" and immediately getting an empty
        response, we tell SQS to hold the connection open for up to 20 seconds
        and return as soon as a message arrives. This reduces API calls and cost.
    """
    log.info(f"Worker started. Polling queue: {QUEUE_URL}")

    while True:
        response = sqs.receive_message(
            QueueUrl=QUEUE_URL,
            MaxNumberOfMessages=1,       # process one job at a time
            WaitTimeSeconds=POLL_WAIT,   # long polling
        )

        messages = response.get("Messages", [])

        if not messages:
            log.info("Queue empty, waiting...")
            time.sleep(SLEEP_EMPTY)
            continue

        message = messages[0]
        receipt_handle = message["ReceiptHandle"]

        try:
            body = json.loads(message["Body"])
            job_id    = body["job_id"]
            tenant_id = body["tenant_id"]

            process_job(job_id, tenant_id)

            # Delete message ONLY after successful processing
            # If process_job raises an exception, we skip this line,
            # the message stays in the queue, and retries after visibility timeout
            sqs.delete_message(QueueUrl=QUEUE_URL, ReceiptHandle=receipt_handle)
            log.info(f"Message deleted for job {job_id}")

        except Exception as e:
            log.error(f"Failed to process message: {e}")
            # Do NOT delete the message — SQS will retry it


if __name__ == "__main__":
    poll_loop()
