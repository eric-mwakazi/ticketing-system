# Least-privilege policy for the backend. Attach it to the role (or user)
# the API runs as: ECS task role, EC2 instance profile, etc.
#
# The SSM resource uses the parameter path instead of referencing the
# parameters, so the access-key parameters below can depend on this policy
# without creating a dependency cycle.
data "aws_iam_policy_document" "app" {
  statement {
    sid       = "AttachmentObjects"
    actions   = ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.attachments.arn}/*"]
  }

  statement {
    sid       = "ReadAppSettings"
    actions   = ["ssm:GetParameters", "ssm:GetParameter"]
    resources = ["arn:aws:ssm:${var.aws_region}:${data.aws_caller_identity.current.account_id}:parameter${local.ssm_prefix}/*"]
  }
}

resource "aws_iam_policy" "app" {
  name        = "${var.project}-${var.environment}-backend-storage"
  description = "Lets the ticketing backend upload and presign attachments and read its settings."
  policy      = data.aws_iam_policy_document.app.json
}

# Optional IAM user + access key for running the backend where neither an IAM
# role nor an AWS profile is available. Off by default
# (create_app_access_key = false). The key is written to Parameter Store (see
# ssm.tf). Prefer an AWS profile locally and an IAM role on servers.
resource "aws_iam_user" "app" {
  count = var.create_app_access_key ? 1 : 0

  name = "${var.project}-${var.environment}-backend"
}

resource "aws_iam_user_policy_attachment" "app" {
  count = var.create_app_access_key ? 1 : 0

  user       = aws_iam_user.app[0].name
  policy_arn = aws_iam_policy.app.arn
}

resource "aws_iam_access_key" "app" {
  count = var.create_app_access_key ? 1 : 0

  user = aws_iam_user.app[0].name

  depends_on = [aws_iam_user_policy_attachment.app]
}
