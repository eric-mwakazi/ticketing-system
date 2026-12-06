# Stops the web VM every evening and starts it every morning with EventBridge
# Scheduler. The VM cannot start itself, so this runs outside it, in AWS.
#
# The Elastic IP and the disk are kept across a stop, so the address and data
# stay the same. Docker and nginx start again on boot (restart: unless-stopped).
# While the VM is stopped the app, monitoring and CI/CD deploys are all off.

data "aws_iam_policy_document" "vm_schedule_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }

    # Only schedules from this account can use the role.
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

data "aws_iam_policy_document" "vm_schedule" {
  statement {
    actions = ["ec2:StartInstances", "ec2:StopInstances"]
    resources = [
      "arn:aws:ec2:${var.aws_region}:${data.aws_caller_identity.current.account_id}:instance/${aws_instance.web.id}",
    ]
  }
}

resource "aws_iam_role" "vm_schedule" {
  count = var.enable_vm_schedule ? 1 : 0

  name               = "${var.project}-${var.environment}-vm-schedule"
  assume_role_policy = data.aws_iam_policy_document.vm_schedule_trust.json
}

resource "aws_iam_role_policy" "vm_schedule" {
  count = var.enable_vm_schedule ? 1 : 0

  name   = "start-stop-web-vm"
  role   = aws_iam_role.vm_schedule[0].id
  policy = data.aws_iam_policy_document.vm_schedule.json
}

resource "aws_scheduler_schedule" "vm_stop" {
  count = var.enable_vm_schedule ? 1 : 0

  name                         = "${var.project}-${var.environment}-vm-stop"
  description                  = "Stop the web VM in the evening"
  schedule_expression          = var.vm_stop_cron
  schedule_expression_timezone = var.vm_schedule_timezone

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = "arn:aws:scheduler:::aws-sdk:ec2:stopInstances"
    role_arn = aws_iam_role.vm_schedule[0].arn
    input    = jsonencode({ InstanceIds = [aws_instance.web.id] })
  }
}

resource "aws_scheduler_schedule" "vm_start" {
  count = var.enable_vm_schedule ? 1 : 0

  name                         = "${var.project}-${var.environment}-vm-start"
  description                  = "Start the web VM in the morning"
  schedule_expression          = var.vm_start_cron
  schedule_expression_timezone = var.vm_schedule_timezone

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = "arn:aws:scheduler:::aws-sdk:ec2:startInstances"
    role_arn = aws_iam_role.vm_schedule[0].arn
    input    = jsonencode({ InstanceIds = [aws_instance.web.id] })
  }
}
