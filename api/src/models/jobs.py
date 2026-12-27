from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class CreateJobRequest(BaseModel):
    doc_type: str        # invoice | purchase_order | bank_statement
    file_names: list[str]  # list of filenames the client wants to upload


class PresignedUrlItem(BaseModel):
    file_name: str
    upload_url: str   # the presigned S3 URL the browser uploads to directly
    s3_key: str       # the S3 path where the file will be stored


class CreateJobResponse(BaseModel):
    job_id: str
    upload_urls: list[PresignedUrlItem]


class StartJobRequest(BaseModel):
    s3_keys: list[str]  # S3 keys that have been uploaded and are ready to process


class JobStatusResponse(BaseModel):
    id: str
    status: str
    doc_type: str
    total_docs: Optional[int]
    processed_docs: int
    error_message: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]
