
variable "aws_region" {
  description = "AWS deployment region"
  type        = string
  default     = "us-east-1"
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.micro"
}

variable "ssh_key_path" {
  description = "Path to an existing SSH PUBLIC key (.pub). Terraform registers it with AWS as the key pair; it never creates a key and never reads the private key."
  type        = string
  default     = "~/.ssh/ticketing-dev.pub"

  validation {
    condition     = fileexists(pathexpand(var.ssh_key_path))
    error_message = "No SSH public key found at ssh_key_path. Create a key pair (ssh-keygen -t rsa -b 4096 -f <path>) and point ssh_key_path at the .pub file."
  }
}

variable "key_pair_name" {
  description = "AWS EC2 key pair name"
  type        = string
  default     = "ticketing-dev"
}


variable "s3_test_path" {
  description = "Directory containing upload/sample.txt and download destination."
  type        = string
  default     = "./test-data"
}

variable "project" {
  description = "Project name, used in resource names and tags."
  type        = string
  default     = "ticketing"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)."
  type        = string
  default     = "dev"
}

variable "bucket_name" {
  description = "S3 bucket name. Leave empty to use <project>-<environment>-attachments-<account id>."
  type        = string
  default     = ""

  validation {
    condition     = var.bucket_name == "" || can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "bucket_name must be 3-63 characters: lowercase letters, numbers, dots and hyphens."
  }
}

variable "force_destroy" {
  description = "Allow terraform destroy to delete the bucket even if it contains files."
  type        = bool
  # Set to true to allow deletion of non-empty S3 buckets during terraform destroy.
  default = true
}

variable "presign_expire_minutes" {
  description = "Lifetime of presigned download URLs, stored in S3_PRESIGN_EXPIRE_MINUTES."
  type        = number
  default     = 15

  validation {
    condition     = var.presign_expire_minutes >= 1 && var.presign_expire_minutes <= 10080
    error_message = "presign_expire_minutes must be between 1 and 10080 (7 days)."
  }
}

variable "ssm_parameter_prefix" {
  description = "Parameter Store path for the app settings. The backend's SSM_PARAMETER_PREFIX must match."
  type        = string
  default     = "/ticketing"

  validation {
    condition     = can(regex("^/[A-Za-z0-9_.\\-]+[A-Za-z0-9_.\\-/]*$", var.ssm_parameter_prefix))
    error_message = "ssm_parameter_prefix must start with / and contain only letters, numbers, . _ - and /. A trailing / is ignored."
  }
}

variable "abort_incomplete_upload_days" {
  description = "Delete unfinished multipart uploads after this many days."
  type        = number
  default     = 7
}

variable "create_app_access_key" {
  description = "Create an IAM user and access key for the backend and store them in Parameter Store as S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY. Off by default: use your AWS profile locally and an IAM role on EC2. The secret ends up in Terraform state."
  type        = bool
  default     = false
}

variable "noncurrent_version_days" {
  description = "Delete old object versions this many days after they are replaced or deleted."
  type        = number
  # default     = 1
  default     = 30
}

variable "access_log_retention_days" {
  description = "Delete S3 access logs after this many days."
  type        = number
  default     = 90
}

variable "enable_vm_schedule" {
  description = "Stop the VM every evening and start it every morning (saves cost). Turn off to keep it running all the time."
  type        = bool
  default     = true
}

variable "vm_schedule_timezone" {
  description = "IANA timezone the stop and start times are written in. East Africa Time is Africa/Nairobi (UTC+3, no daylight saving)."
  type        = string
  default     = "Africa/Nairobi"
}

variable "vm_stop_cron" {
  description = "When to stop the VM, as an EventBridge cron expression in vm_schedule_timezone. Default: every day at 17:00."
  type        = string
  default     = "cron(0 17 * * ? *)"
}

variable "vm_start_cron" {
  description = "When to start the VM, as an EventBridge cron expression in vm_schedule_timezone. Default: every day at 09:00. For weekdays only use cron(0 9 ? * MON-FRI *)."
  type        = string
  default     = "cron(0 9 * * ? *)"
}

variable "vm_notification_email" {
  description = "Email address told when the VM starts stopping or is running again. Empty turns notifications off. AWS sends a confirmation email that must be accepted once."
  type        = string
  default     = ""

  validation {
    condition     = var.vm_notification_email == "" || can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.vm_notification_email))
    error_message = "vm_notification_email must be an email address or empty."
  }
}
