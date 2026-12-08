
output "instance_id" {
  description = "Set as the GitHub repository variable SSM_INSTANCE_ID."
  value = aws_instance.web.id
}

output "application_url" {
  description = "URL to access the application"
  value       = "http://${aws_eip.web.public_ip}"
}

output "instance_public_ip" {
  description = "Static Elastic IP address"
  value       = aws_eip.web.public_ip
}

output "ssh_command" {
  description = "SSH connection command"
  value       = "ssh -i ${trimsuffix(var.ssh_key_path, ".pub")} ubuntu@${aws_eip.web.public_ip}"
}

output "bucket_name" {
  description = "Attachments bucket name."
  value       = aws_s3_bucket.attachments.bucket
}

output "bucket_arn" {
  description = "Attachments bucket ARN."
  value       = aws_s3_bucket.attachments.arn
}

output "ssm_parameter_prefix" {
  description = "Set this as SSM_PARAMETER_PREFIX in the backend's .env."
  value       = local.ssm_prefix
}

output "ssm_parameter_names" {
  description = "Parameters created in Parameter Store."
  value = sort(concat(
    [for p in aws_ssm_parameter.app : p.name],
    aws_ssm_parameter.s3_access_key_id[*].name,
    aws_ssm_parameter.s3_secret_access_key[*].name,
  ))
}

output "app_iam_user_name" {
  description = "IAM user whose access key is stored in Parameter Store (empty if create_app_access_key is false)."
  value       = one(aws_iam_user.app[*].name)
}

output "app_policy_arn" {
  description = "IAM policy to attach to the backend's role."
  value       = aws_iam_policy.app.arn
}

output "s3_url" {
  description = "Regional URL of the bucket (also stored in Parameter Store as S3_URL)."
  value       = "https://${aws_s3_bucket.attachments.bucket_regional_domain_name}"
}

output "backend_env" {
  description = "Recommended backend .env: settings are read from Parameter Store."
  value       = <<-EOT
    AWS_REGION=${var.aws_region}
    SSM_PARAMETER_PREFIX=${local.ssm_prefix}
  EOT
}

output "backend_env_direct" {
  description = "Alternative backend .env without Parameter Store (values read from .env)."
  value       = <<-EOT
    AWS_REGION=${var.aws_region}
    S3_BUCKET=${aws_s3_bucket.attachments.bucket}
    S3_REGION=${var.aws_region}
    S3_PRESIGN_EXPIRE_MINUTES=${var.presign_expire_minutes}
  EOT
}
output "github_deploy_role_arn" {
  description = "Set as the GitHub repository variable AWS_DEPLOY_ROLE_ARN."
  value       = aws_iam_role.github_deploy.arn
}
