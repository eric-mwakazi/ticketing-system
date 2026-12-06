# Check whether an SSH private key already exists
locals {
  expanded_ssh_key_path = pathexpand(var.ssh_key_path)
  ssh_key_exists        = fileexists(pathexpand(var.ssh_key_path))
}

# Read existing private key when available
data "local_file" "existing_ssh_key" {
  count    = local.ssh_key_exists ? 1 : 0
  filename = local.expanded_ssh_key_path
}

# Generate a new key only when one does not exist
resource "tls_private_key" "ssh" {
  count     = local.ssh_key_exists ? 0 : 1
  algorithm = "RSA"
  rsa_bits  = 4096
}

# Derive the public key from an existing private key
data "tls_public_key" "existing" {
  count           = local.ssh_key_exists ? 1 : 0
  private_key_pem = data.local_file.existing_ssh_key[0].content
}

# Select the existing or newly generated public key
locals {
  ssh_public_key = local.ssh_key_exists ? (
    data.tls_public_key.existing[0].public_key_openssh
  ) : tls_private_key.ssh[0].public_key_openssh
}

# Register the public key with AWS
resource "aws_key_pair" "web" {
  key_name   = var.key_pair_name
  public_key = local.ssh_public_key
}

# Save the generated private key only when creating a new one
resource "local_sensitive_file" "private_key" {
  count = local.ssh_key_exists ? 0 : 1

  content         = tls_private_key.ssh[0].private_key_pem
  filename        = local.expanded_ssh_key_path
  file_permission = "0600"

  depends_on = [
    aws_key_pair.web
  ]
}