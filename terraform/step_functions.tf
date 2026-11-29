# -----------------------------------------------------------------------------
# AWS Step Functions State Machine: End-to-End Orchestration
# -----------------------------------------------------------------------------

resource "aws_sfn_state_machine" "pipeline" {
  name     = "${var.project_name}-pipeline-orchestrator-${var.environment}"
  # ใช้ LabRole ที่ดึงมาจาก main.tf แทนการสร้าง IAM Role ใหม่
  role_arn = data.aws_iam_role.lab_role.arn

  definition = jsonencode({
    Comment = "Dubaimai End-to-End Big Data Critical-Path Pipeline"
    StartAt = "IngestWeatherData"
    States = {
      IngestWeatherData = {
        Type     = "Task"
        Resource = aws_lambda_function.weather_ingestion.arn
        Next     = "TransformAndValidate"
        Retry = [
          {
            ErrorEquals     = ["States.TaskFailed"]
            IntervalSeconds = 3
            MaxAttempts     = 2
            BackoffRate     = 2.0
          }
        ]
        ResultPath = "$.ingestion_result"
      }
      TransformAndValidate = {
        Type     = "Task"
        Resource = aws_lambda_function.data_transformation.arn
        Next     = "AnalyzeResearchQuestions"
        Retry = [
          {
            ErrorEquals     = ["States.TaskFailed"]
            IntervalSeconds = 2
            MaxAttempts     = 2
            BackoffRate     = 2.0
          }
        ]
        ResultPath = "$.transformation_result"
      }
      AnalyzeResearchQuestions = {
        Type     = "Task"
        Resource = aws_lambda_function.research_analysis.arn
        End      = true
      }
    }
  })
}

# -----------------------------------------------------------------------------
# Optional EventBridge Rule to trigger Step Functions automatically
# -----------------------------------------------------------------------------

resource "aws_cloudwatch_event_rule" "sfn_schedule" {
  count               = var.schedule_cron != "" ? 1 : 0
  name                = "${var.project_name}-sfn-cron-${var.environment}"
  description         = "Periodic trigger for Dubaimai Step Functions State Machine"
  schedule_expression = var.schedule_cron
}

resource "aws_cloudwatch_event_target" "sfn_target" {
  count    = var.schedule_cron != "" ? 1 : 0
  rule     = aws_cloudwatch_event_rule.sfn_schedule[0].name
  arn      = aws_sfn_state_machine.pipeline.arn
  # ใช้ LabRole แทน role ที่สร้างขึ้นมาใหม่
  role_arn = data.aws_iam_role.lab_role.arn
}
