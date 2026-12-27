# Secret container for app secrets (OPENAI_API_KEY, JWT_SECRET).
# Terraform creates ONLY the container — you populate the secret value once via
# AWS Console or CLI so sensitive keys never live in Terraform state or git.
resource "aws_secretsmanager_secret" "app" {
  name                    = "${var.project_name}/${var.environment}/app-secrets"
  description             = "Runtime secrets for FinOps API and worker (OPENAI_API_KEY, JWT_SECRET)"
  recovery_window_in_days = var.environment == "prod" ? 30 : 0

  tags = {
    Name = "${var.project_name}-${var.environment}-app-secrets"
  }
}
