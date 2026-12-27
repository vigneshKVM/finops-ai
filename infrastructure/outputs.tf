output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.main.id
}

output "public_subnet_ids" {
  description = "IDs of the two public subnets (ALB + budget-friendly ECS tasks)"
  value       = aws_subnet.public[*].id
}

output "private_subnet_ids" {
  description = "IDs of the two private subnets (RDS PostgreSQL)"
  value       = aws_subnet.private[*].id
}

output "db_subnet_group_name" {
  description = "Name of the RDS subnet group"
  value       = aws_db_subnet_group.main.name
}

output "documents_bucket_name" {
  description = "Private S3 bucket name for uploaded documents"
  value       = aws_s3_bucket.documents.id
}

output "sqs_jobs_queue_url" {
  description = "URL of the main SQS jobs queue"
  value       = aws_sqs_queue.jobs.url
}

output "sqs_jobs_dlq_url" {
  description = "URL of the SQS dead-letter queue for failed jobs"
  value       = aws_sqs_queue.jobs_dlq.url
}

output "ecr_api_repository_url" {
  description = "ECR URL for pushing the api Docker image"
  value       = aws_ecr_repository.api.repository_url
}

output "ecr_worker_repository_url" {
  description = "ECR URL for pushing the worker Docker image"
  value       = aws_ecr_repository.worker.repository_url
}

output "app_secrets_arn" {
  description = "ARN of the Secrets Manager container for OPENAI_API_KEY and JWT_SECRET"
  value       = aws_secretsmanager_secret.app.arn
}

output "rds_endpoint" {
  description = "RDS PostgreSQL endpoint (host:port)"
  value       = aws_db_instance.postgres.endpoint
}

output "alb_dns_name" {
  description = "Public DNS name of the Application Load Balancer (API base URL)"
  value       = aws_lb.api.dns_name
}

output "ecs_cluster_name" {
  description = "Name of the ECS Fargate cluster"
  value       = aws_ecs_cluster.main.name
}

output "api_log_group" {
  description = "CloudWatch log group for the API container"
  value       = aws_cloudwatch_log_group.api.name
}

output "worker_log_group" {
  description = "CloudWatch log group for the worker container"
  value       = aws_cloudwatch_log_group.worker.name
}

output "frontend_bucket_name" {
  description = "Private S3 bucket name for uploading frontend/dist/"
  value       = aws_s3_bucket.frontend.id
}

output "cloudfront_distribution_id" {
  description = "CloudFront distribution ID (for cache invalidation after deploys)"
  value       = aws_cloudfront_distribution.frontend.id
}

output "frontend_url" {
  description = "Public HTTPS URL of the React frontend on CloudFront"
  value       = "https://${aws_cloudfront_distribution.frontend.domain_name}"
}



