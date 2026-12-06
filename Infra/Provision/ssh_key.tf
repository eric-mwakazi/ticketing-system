# Uses an SSH key pair that already exists on this machine. Terraform does not
# create or write any key, and never reads the private key. Set var.ssh_key_path
# to the PUBLIC key (default ~/.ssh/ticketing-dev.pub); it is registered with AWS
# as the key pair.
resource "aws_key_pair" "web" {
  key_name   = var.key_pair_name
  public_key = trimspace(file(pathexpand(var.ssh_key_path)))
}
