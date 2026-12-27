import os
import sys
import json
import boto3
from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db import execute_query, execute_write
from middleware.auth import get_current_user
from models.jobs import CreateJobRequest, CreateJobResponse, PresignedUrlItem, JobStatusResponse, StartJobRequest

router = APIRouter(prefix="/jobs", tags=["jobs"])

S3_BUCKET  = os.getenv("S3_BUCKET_NAME")
QUEUE_URL  = os.getenv("SQS_QUEUE_URL")
AWS_ENDPOINT = os.getenv("AWS_ENDPOINT_URL")

s3 = boto3.client(
    "s3",
    endpoint_url=AWS_ENDPOINT,
    region_name=os.getenv("AWS_DEFAULT_REGION"),
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
)

sqs = boto3.client(
    "sqs",
    endpoint_url=AWS_ENDPOINT,
    region_name=os.getenv("AWS_DEFAULT_REGION"),
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
)


@router.post("", response_model=CreateJobResponse)
def create_job(body: CreateJobRequest, user=Depends(get_current_user)):
    """
    Creates an upload job and returns presigned S3 URLs for each file.

    Flow:
        1. Create upload_job row in DB
        2. For each file, generate a presigned S3 URL
        3. Return the job_id and presigned URLs to the client
        4. After the client finishes uploading all files to S3, it calls
           POST /jobs/{job_id}/start to enqueue the SQS message for the worker.

    What is a presigned URL?
        Normally only AWS credentials can upload to S3.
        A presigned URL is a time-limited URL that allows anyone who has it
        to upload one specific file to one specific S3 path.
        The browser uploads directly to S3 — the file never passes through our API.
        This keeps the API fast and avoids large file uploads blocking request threads.
    """
    tenant_id = user["tenant_id"]
    user_id   = user["user_id"]

    # Create the job row
    job = execute_write(
        """
        INSERT INTO upload_jobs (tenant_id, created_by, doc_type, total_docs)
        VALUES (%s, %s, %s, %s) RETURNING id
        """,
        (tenant_id, user_id, body.doc_type, len(body.file_names))
    )
    job_id = str(job[0]["id"])

    # Generate a presigned URL for each file
    upload_urls = []
    for file_name in body.file_names:
        s3_key = f"{tenant_id}/{body.doc_type}/{job_id}/{file_name}"

        presigned_url = s3.generate_presigned_url(
            "put_object",
            Params={"Bucket": S3_BUCKET, "Key": s3_key},
            ExpiresIn=3600,   # URL valid for 1 hour
        )

        upload_urls.append(PresignedUrlItem(
            file_name=file_name,
            upload_url=presigned_url,
            s3_key=s3_key,
        ))

    return CreateJobResponse(job_id=job_id, upload_urls=upload_urls)


@router.post("/{job_id}/start")
def start_job(job_id: str, body: StartJobRequest, user=Depends(get_current_user)):
    """
    Confirms all files are uploaded to S3 and enqueues the job for the worker.
    Called by the frontend after all presigned PUT uploads succeed.
    """
    tenant_id = user["tenant_id"]

    rows = execute_query(
        """
        SELECT id, status, doc_type
        FROM upload_jobs
        WHERE id = %s AND tenant_id = %s
        """,
        (job_id, tenant_id)
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Job not found")

    job = rows[0]
    if job["status"] != "queued":
        raise HTTPException(status_code=409, detail=f"Job is already {job['status']}")

    if not body.s3_keys:
        raise HTTPException(status_code=400, detail="s3_keys cannot be empty")

    expected_prefix = f"{tenant_id}/{job['doc_type']}/{job_id}/"
    for s3_key in body.s3_keys:
        if not s3_key.startswith(expected_prefix):
            raise HTTPException(status_code=400, detail=f"Invalid s3_key for job: {s3_key}")
        try:
            s3.head_object(Bucket=S3_BUCKET, Key=s3_key)
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code", "")
            if code in ("404", "NoSuchKey", "NotFound"):
                raise HTTPException(
                    status_code=400,
                    detail=f"File not found in S3: {s3_key}",
                )
            raise

    sqs.send_message(
        QueueUrl=QUEUE_URL,
        MessageBody=json.dumps({
            "job_id": job_id,
            "tenant_id": tenant_id,
            "doc_type": job["doc_type"],
            "s3_keys": body.s3_keys,
        }),
    )

    return {"job_id": job_id, "status": "queued"}


@router.get("", response_model=list[JobStatusResponse])
def list_jobs(user=Depends(get_current_user)):
    """Returns all upload jobs for this tenant, newest first."""
    rows = execute_query(
        """
        SELECT id, status, doc_type, total_docs, processed_docs,
               error_message, created_at, completed_at
        FROM upload_jobs
        WHERE tenant_id = %s
        ORDER BY created_at DESC
        """,
        (user["tenant_id"],)
    )
    return rows


@router.get("/{job_id}", response_model=JobStatusResponse)
def get_job(job_id: str, user=Depends(get_current_user)):
    """
    Returns the status of a single job.
    The frontend polls this every 2 seconds to show upload progress.
    """
    rows = execute_query(
        """
        SELECT id, status, doc_type, total_docs, processed_docs,
               error_message, created_at, completed_at
        FROM upload_jobs
        WHERE id = %s AND tenant_id = %s
        """,
        (job_id, user["tenant_id"])
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Job not found")
    return rows[0]
