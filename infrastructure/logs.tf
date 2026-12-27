# CloudWatch log groups capture stdout/stderr from both containers.
# Setting retention avoids paying to store old logs forever.
resource "aws_cloudwatch_log_group" "api" {
  name              = "/ecs/${var.project_name}-${var.environment}-api"
  retention_in_days = 14

  tags = {
    Name = "${var.project_name}-${var.environment}-api-logs"
  }
}

resource "aws_cloudwatch_log_group" "worker" {
  name              = "/ecs/${var.project_name}-${var.environment}-worker"
  retention_in_days = 14

  tags = {
    Name = "${var.project_name}-${var.environment}-worker-logs"
  }
}
