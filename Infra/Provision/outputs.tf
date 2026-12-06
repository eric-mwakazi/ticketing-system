
output "instance_id" {
  value = aws_instance.web.id
}

output "static_public_ip" {
  description = "EC2 Elastic IP address"
  value       = aws_eip.web.public_ip
}

output "application_url" {
  description = "URL to access the application"
  value = "http://${aws_eip.web.public_ip}"
}

output "ssh_command" {
  description = "SSH command to access the EC2 instance"
  value = "ssh -i ${var.ssh_key_path} ubuntu@${aws_eip.web.public_ip}"
}
