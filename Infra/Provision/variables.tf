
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
  description = "Path to the SSH private key"
  type        = string
  default     = "~/.ssh/ticketing-dev.pem"
}

variable "key_pair_name" {
  description = "AWS EC2 key pair name"
  type        = string
  default     = "ticketing-dev"
}

variable "ssh_custom_port" {
  description = "Custom SSH port for the EC2 instance"
  type        = number
  default     = 2368
}