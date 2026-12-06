# Emails when the web VM starts shutting down and when it is running again.
# Triggered by EC2's own state-change events, so it covers the schedule,
# a manual stop in the console, and a stop from the CLI alike.
#
# AWS sends one confirmation email to the address. Until it is accepted,
# nothing is delivered.

locals {
  vm_notify = var.vm_notification_email != ""
}

# checkov:skip=CKV_AWS_26:EventBridge cannot publish to a topic encrypted with the AWS-managed SNS key. The messages hold only the instance id and state.
resource "aws_sns_topic" "vm_state" {
  count = local.vm_notify ? 1 : 0

  name = "${var.project}-${var.environment}-vm-state"
}

resource "aws_sns_topic_subscription" "vm_state_email" {
  count = local.vm_notify ? 1 : 0

  topic_arn = aws_sns_topic.vm_state[0].arn
  protocol  = "email"
  endpoint  = var.vm_notification_email
}

data "aws_iam_policy_document" "vm_state_topic" {
  count = local.vm_notify ? 1 : 0

  statement {
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.vm_state[0].arn]

    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }

    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_cloudwatch_event_rule.vm_state[0].arn]
    }
  }
}

resource "aws_sns_topic_policy" "vm_state" {
  count = local.vm_notify ? 1 : 0

  arn    = aws_sns_topic.vm_state[0].arn
  policy = data.aws_iam_policy_document.vm_state_topic[0].json
}

resource "aws_cloudwatch_event_rule" "vm_state" {
  count = local.vm_notify ? 1 : 0

  name        = "${var.project}-${var.environment}-vm-state"
  description = "Web VM is stopping or running"

  event_pattern = jsonencode({
    source        = ["aws.ec2"]
    "detail-type" = ["EC2 Instance State-change Notification"]
    detail = {
      state         = ["stopping", "running"]
      "instance-id" = [aws_instance.web.id]
    }
  })
}

resource "aws_cloudwatch_event_target" "vm_state_email" {
  count = local.vm_notify ? 1 : 0

  rule = aws_cloudwatch_event_rule.vm_state[0].name
  arn  = aws_sns_topic.vm_state[0].arn

  input_transformer {
    input_paths = {
      id    = "$.detail.instance-id"
      state = "$.detail.state"
      time  = "$.time"
    }
    input_template = "\"The ${var.project} web VM (<id>) is now <state> at <time> UTC.\""
  }
}
