
terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  # State is local by default. For a team, move it to a remote backend, e.g.:
  #
  # backend "s3" {
  #   bucket       = "<state-bucket>"
  #   key          = "ticketing/provision.tfstate"
  #   region       = "<region>"
  #   use_lockfile = true
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = var.project
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
