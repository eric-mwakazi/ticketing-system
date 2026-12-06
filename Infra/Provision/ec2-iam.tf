
# Allow EC2 to assume this role
data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

# IAM role for the ticketing EC2 instance
resource "aws_iam_role" "web" {
  name               = "${var.project}-${var.environment}-ec2-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

# Attach the existing backend storage policy
resource "aws_iam_role_policy_attachment" "web_storage" {
  role       = aws_iam_role.web.name
  policy_arn = aws_iam_policy.app.arn
}

# Instance profile connects the role to EC2
resource "aws_iam_instance_profile" "web" {
  name = "${var.project}-${var.environment}-ec2-profile"
  role = aws_iam_role.web.name
}
