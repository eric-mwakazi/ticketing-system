
# Get my local public IP for SSH access
data "http" "my_ip" {
  url = "https://ifconfig.me/ip"
}

locals {
  ssh_allowed_cidr = "${trimspace(data.http.my_ip.response_body)}/32"
}

# Network: the account's default VPC, managed here so that terraform apply
# creates it when it is missing and terraform destroy deletes it with
# everything in it (see default-vpc.tf). VPCs, subnets and internet gateways
# cost nothing.
data "aws_availability_zones" "available" {
  state = "available"
}

# Latest Ubuntu 24.04 LTS AMI
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

# Security group
resource "aws_security_group" "web_sg" {
  name        = "ticketing-web-sg"
  description = "Allow SSH and HTTP traffic"
  vpc_id      = aws_default_vpc.default.id

  ingress {
    description = "SSH access from my IP"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [local.ssh_allowed_cidr]
  }

  ingress {
    description = "HTTP access"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "ticketing-web-sg"
  }

  # Deleted before the VPC cleanup runs on destroy.
  depends_on = [terraform_data.default_vpc_cleanup]
}

# EC2 instance
resource "aws_instance" "web" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  subnet_id              = aws_default_subnet.web.id
  key_name               = aws_key_pair.web.key_name
  vpc_security_group_ids = [aws_security_group.web_sg.id]

  associate_public_ip_address = false

  # Attach IAM role to EC2
  iam_instance_profile = aws_iam_instance_profile.web.name

  user_data = file("${path.module}/user-data.sh")

  root_block_device {
    volume_size           = 10
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"

    # Needed if Docker bridge containers must retrieve
    # temporary credentials through EC2 instance metadata.
    http_put_response_hop_limit = 2
  }

  # Ensure the IAM role and policy attachment are created before the EC2 instance
  depends_on = [
    aws_iam_role_policy_attachment.web_storage,
    aws_iam_instance_profile.web
  ]
  tags = {
    Name        = "ticketing-web-server"
    Environment = var.environment
  }
}


# Allocate a static Elastic IP
resource "aws_eip" "web" {
  domain = "vpc"

  # Released before the internet gateway is removed on destroy.
  depends_on = [terraform_data.default_vpc_cleanup]

  tags = {
    Name = "ticketing-web-eip"
  }
}

# Associate Elastic IP with EC2
resource "aws_eip_association" "web" {
  instance_id   = aws_instance.web.id
  allocation_id = aws_eip.web.id
}
