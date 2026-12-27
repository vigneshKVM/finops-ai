variable "aws_region" {
  description = "AWS region to deploy all resources into (matches LocalStack config)"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Prefix used for naming AWS resources"
  type        = string
  default     = "finops-ai"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "vpc_cidr" {
  description = "IP address range for the VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "allowed_origins" {
  description = "Frontend origins allowed to upload to S3 via presigned URLs (add CloudFront URL in Step 9.6)"
  type        = list(string)
  default     = ["http://localhost:5173"]
}

variable "db_name" {
  description = "PostgreSQL database name (matches docker-compose.yml)"
  type        = string
  default     = "finops"
}

variable "db_username" {
  description = "Master username for RDS PostgreSQL"
  type        = string
  default     = "finops"
}

variable "db_password" {
  description = "Master password for RDS PostgreSQL — pass via TF_VAR_db_password or gitignored terraform.tfvars (never commit)"
  type        = string
  sensitive   = true
}

variable "db_instance_class" {
  description = "RDS instance size (db.t4g.micro is the cheapest Graviton tier for dev/learning)"
  type        = string
  default     = "db.t4g.micro"
}

