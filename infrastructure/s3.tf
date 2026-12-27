# Private S3 bucket for uploaded invoices, POs, and bank statements.
# bucket_prefix avoids global naming collisions without needing an extra random provider.
resource "aws_s3_bucket" "documents" {
  bucket_prefix = "${var.project_name}-${var.environment}-docs-"
  force_destroy = var.environment != "prod"

  tags = {
    Name = "${var.project_name}-${var.environment}-documents"
  }
}

# Block ALL public access — browsers upload/download strictly through short-lived presigned URLs
resource "aws_s3_bucket_public_access_block" "documents" {
  bucket = aws_s3_bucket.documents.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Encrypt every uploaded financial document at rest (AES-256, free)
resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Keep version history to protect against accidental overwrites or deletes
resource "aws_s3_bucket_versioning" "documents" {
  bucket = aws_s3_bucket.documents.id

  versioning_configuration {
    status = "Enabled"
  }
}

# Allow the React frontend to PUT files directly to S3 using presigned URLs
resource "aws_s3_bucket_cors_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id

  cors_rule {
    allowed_headers = ["*"]
    allowed_methods = ["PUT", "GET", "HEAD"]
    allowed_origins = concat(
      var.allowed_origins,
      ["https://${aws_cloudfront_distribution.frontend.domain_name}"]
    )
    expose_headers  = ["ETag"]
    max_age_seconds = 3000
  }
}
