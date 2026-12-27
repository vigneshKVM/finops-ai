# Dead-Letter Queue (DLQ): collects jobs that fail 3 times so a bad PDF doesn't
# loop forever and repeatedly burn OpenAI API tokens.
resource "aws_sqs_queue" "jobs_dlq" {
  name                      = "${var.project_name}-${var.environment}-jobs-dlq"
  message_retention_seconds = 1209600 # 14 days to inspect failed messages

  tags = {
    Name = "${var.project_name}-${var.environment}-jobs-dlq"
  }
}

# Main processing queue: API sends job messages here; Python worker polls them.
resource "aws_sqs_queue" "jobs" {
  name                       = "${var.project_name}-${var.environment}-jobs"
  visibility_timeout_seconds = 300 # matches worker/main.py retry window (5 min)
  receive_wait_time_seconds  = 20  # long polling cuts down empty requests & cost
  message_retention_seconds  = 345600

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.jobs_dlq.arn
    maxReceiveCount     = 3
  })

  tags = {
    Name = "${var.project_name}-${var.environment}-jobs"
  }
}
