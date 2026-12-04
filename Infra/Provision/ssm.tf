locals {
  ssm_prefix = trimsuffix(var.ssm_parameter_prefix, "/")

  # S3_BUCKET, S3_REGION and S3_PRESIGN_EXPIRE_MINUTES are what the backend
  # reads (be/app/storage.py). S3_URL is stored for reference and for other
  # consumers. None of these are secrets, but they are stored as
  # SecureString anyway (free, using the AWS-managed aws/ssm key) so
  # everything in Parameter Store is encrypted. AWS credentials are only
  # stored here when create_app_access_key is true.
  app_settings = {
    S3_BUCKET                 = aws_s3_bucket.attachments.bucket
    S3_REGION                 = var.aws_region
    S3_URL                    = "https://${aws_s3_bucket.attachments.bucket_regional_domain_name}"
    S3_PRESIGN_EXPIRE_MINUTES = tostring(var.presign_expire_minutes)
  }
}

resource "aws_ssm_parameter" "app" {
  #checkov:skip=CKV_AWS_337:The AWS-managed aws/ssm key is used to avoid the cost of a customer-managed KMS key
  for_each = local.app_settings

  name        = "${local.ssm_prefix}/${each.key}"
  description = "Ticketing backend setting ${each.key}"
  type        = "SecureString"
  value       = each.value
}

# Access key for the backend's IAM user (only when create_app_access_key is
# true). Both values are SecureString and are also kept in the Terraform
# state, so protect the state.
resource "aws_ssm_parameter" "s3_access_key_id" {
  count = var.create_app_access_key ? 1 : 0

  name        = "${local.ssm_prefix}/S3_ACCESS_KEY_ID"
  description = "Ticketing backend setting S3_ACCESS_KEY_ID"
  type        = "SecureString"
  value       = aws_iam_access_key.app[0].id
}

resource "aws_ssm_parameter" "s3_secret_access_key" {
  count = var.create_app_access_key ? 1 : 0

  name        = "${local.ssm_prefix}/S3_SECRET_ACCESS_KEY"
  description = "Ticketing backend setting S3_SECRET_ACCESS_KEY"
  type        = "SecureString"
  value       = aws_iam_access_key.app[0].secret
}
