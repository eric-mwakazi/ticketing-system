# Deploys new images to the VM from GitHub Actions without opening SSH.
#
#   GitHub Actions --(OIDC)--> IAM role --(ssm:SendCommand)--> SSM agent on the VM
#
# 1. The VM role gets AmazonSSMManagedInstanceCore, so the SSM agent can register.
# 2. A GitHub OIDC identity provider and a deploy role that only the update-image
#    workflow of this repository can assume.
# 3. The deploy role can only run AWS-RunShellScript on this one instance.

variable "github_repository" {
  description = "GitHub repository (owner/name) whose workflows may assume the deploy role."
  type        = string
  default     = "eric-mwakazi/ticketing-system"
}

variable "github_deploy_ref" {
  description = "Git ref of the workflow allowed to deploy. repository_dispatch workflows run on the default branch."
  type        = string
  default     = "refs/heads/release"
}

variable "create_github_oidc_provider" {
  description = "Create the GitHub OIDC provider. Set to false if the AWS account already has one (only one per account is allowed)."
  type        = bool
  default     = true
}

# This repository's OIDC tokens use GitHub's immutable-ID subject format:
#   repo:<owner>@<owner_id>/<repo>@<repo_id>:ref:<ref>
# The IDs survive renames, so a new repo reusing the name cannot assume the role.
# Find them with: curl -s https://api.github.com/repos/<owner>/<repo> (owner.id, id)
variable "github_owner_id" {
  description = "Numeric GitHub ID of the repository owner, used in the OIDC sub claim."
  type        = string
  default     = "123241068"
}

variable "github_repository_id" {
  description = "Numeric GitHub ID of the repository, used in the OIDC sub claim."
  type        = string
  default     = "1482495460"
}

locals {
  github_owner     = split("/", var.github_repository)[0]
  github_repo_name = split("/", var.github_repository)[1]
  github_oidc_sub  = "repo:${local.github_owner}@${var.github_owner_id}/${local.github_repo_name}@${var.github_repository_id}:ref:${var.github_deploy_ref}"
}

# 1. SSM agent permissions for the VM
resource "aws_iam_role_policy_attachment" "web_ssm_core" {
  role       = aws_iam_role.web.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# 2. GitHub OIDC provider and deploy role
resource "aws_iam_openid_connect_provider" "github" {
  count = var.create_github_oidc_provider ? 1 : 0

  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_openid_connect_provider" "github" {
  count = var.create_github_oidc_provider ? 0 : 1

  url = "https://token.actions.githubusercontent.com"
}

locals {
  github_oidc_provider_arn = var.create_github_oidc_provider ? aws_iam_openid_connect_provider.github[0].arn : data.aws_iam_openid_connect_provider.github[0].arn
}

data "aws_iam_policy_document" "github_deploy_assume" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [local.github_oidc_provider_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = [local.github_oidc_sub]
    }
  }
}

resource "aws_iam_role" "github_deploy" {
  name               = "${var.project}-${var.environment}-github-deploy"
  description        = "Assumed by the update-image GitHub workflow to run deploy commands on the VM through SSM."
  assume_role_policy = data.aws_iam_policy_document.github_deploy_assume.json
}

# 3. Run Command on this instance only
data "aws_iam_policy_document" "github_deploy" {
  statement {
    sid     = "RunShellScriptOnTheVm"
    actions = ["ssm:SendCommand"]
    resources = [
      "arn:aws:ssm:${var.aws_region}::document/AWS-RunShellScript",
      aws_instance.web.arn,
    ]
  }

  statement {
    sid       = "ReadCommandResults"
    actions   = ["ssm:GetCommandInvocation", "ssm:ListCommandInvocations"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "github_deploy" {
  name   = "ssm-run-command"
  role   = aws_iam_role.github_deploy.id
  policy = data.aws_iam_policy_document.github_deploy.json
}

output "github_deploy_role_arn" {
  description = "Set as the GitHub repository variable AWS_DEPLOY_ROLE_ARN."
  value       = aws_iam_role.github_deploy.arn
}

output "deploy_instance_id" {
  description = "Set as the GitHub repository variable SSM_INSTANCE_ID."
  value       = aws_instance.web.id
}
