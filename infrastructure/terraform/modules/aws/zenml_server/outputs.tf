output "instance_id" {
  value = aws_instance.this.id
}

output "network_interface_id" {
  value = aws_instance.this.primary_network_interface_id
}

output "private_url" {
  value = "http://${aws_instance.this.private_ip}:8080"
}

output "job_security_group_id" {
  value = aws_security_group.jobs.id
}
