# The account's default VPC in this region.
#
# apply:   adopts the default VPC, or creates one if it was deleted. AWS
#          creates a default VPC with a subnet in every availability zone and
#          an internet gateway.
# destroy: deletes all of it, so nothing is left behind. Do not use this in a
#          region where other workloads run in the default VPC: they would
#          block the delete, or lose their network.
#
# Destroy order (Terraform removes dependents first):
#   instance, EIP, security group, web subnet
#   -> terraform_data.default_vpc_cleanup: removes the internet gateway, the
#      other default subnets, the VPC and its DHCP options set
#   -> aws_default_vpc (already gone, which the provider accepts)

resource "aws_default_vpc" "default" {
  force_destroy = true

  tags = {
    Name = "default"
  }
}

# The subnet the VM runs in. No automatic public IP: the Elastic IP is the
# VM's address, and this keeps the instance's associate_public_ip_address
# setting (false) in line with AWS.
resource "aws_default_subnet" "web" {
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = false
  force_destroy           = true

  # Destroyed (after the instance) before the cleanup below runs.
  depends_on = [terraform_data.default_vpc_cleanup]
}

resource "terraform_data" "default_vpc_cleanup" {
  input = {
    vpc_id = aws_default_vpc.default.id
    region = var.aws_region
  }

  # Runs only on destroy. Needs the AWS CLI, logged in, like s3_test.tf.
  provisioner "local-exec" {
    when        = destroy
    interpreter = ["/bin/bash", "-c"]
    command     = <<-EOT
      set -euo pipefail
      VPC="${self.input.vpc_id}"
      export AWS_REGION="${self.input.region}"

      if ! aws ec2 describe-vpcs --vpc-ids "$VPC" >/dev/null 2>&1; then
        echo "VPC $VPC is already gone."
        exit 0
      fi
      DOPT=$(aws ec2 describe-vpcs --vpc-ids "$VPC" --query 'Vpcs[0].DhcpOptionsId' --output text)

      for IGW in $(aws ec2 describe-internet-gateways \
          --filters "Name=attachment.vpc-id,Values=$VPC" \
          --query 'InternetGateways[].InternetGatewayId' --output text); do
        echo "Deleting internet gateway $IGW"
        aws ec2 detach-internet-gateway --internet-gateway-id "$IGW" --vpc-id "$VPC"
        aws ec2 delete-internet-gateway --internet-gateway-id "$IGW"
      done

      for SUBNET in $(aws ec2 describe-subnets \
          --filters "Name=vpc-id,Values=$VPC" \
          --query 'Subnets[].SubnetId' --output text); do
        echo "Deleting subnet $SUBNET"
        aws ec2 delete-subnet --subnet-id "$SUBNET"
      done

      echo "Deleting VPC $VPC"
      aws ec2 delete-vpc --vpc-id "$VPC"

      # The DHCP options set outlives the VPC. Remove it unless another VPC
      # uses it ("default" means none was set).
      if [ "$DOPT" != "default" ] && [ "$DOPT" != "None" ]; then
        USERS=$(aws ec2 describe-vpcs --filters "Name=dhcp-options-id,Values=$DOPT" \
          --query 'length(Vpcs)' --output text)
        if [ "$USERS" = "0" ]; then
          echo "Deleting DHCP options $DOPT"
          aws ec2 delete-dhcp-options --dhcp-options-id "$DOPT"
        fi
      fi
    EOT
  }
}
