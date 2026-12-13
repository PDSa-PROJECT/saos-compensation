output "instance_id" {
  value = module.zenml_server.instance_id
}

output "private_server_url" {
  value = module.zenml_server.private_url
}

output "stack_inputs" {
  description = "Save as stack/server.auto.tfvars.json after applying this root. Contains no credentials."
  value = {
    aws_region             = var.aws_region
    private_server_url     = module.zenml_server.private_url
    job_subnet_ids         = [module.vpc.job_subnet_id]
    job_security_group_ids = [module.zenml_server.job_security_group_id]
  }
}

output "connect_command" {
  value = "aws ssm start-session --region ${var.aws_region} --target ${module.zenml_server.instance_id} --document-name AWS-StartPortForwardingSession --parameters '{\"portNumber\":[\"8080\"],\"localPortNumber\":[\"8080\"]}'"
}

output "stop_command" {
  value = "aws ec2 stop-instances --region ${var.aws_region} --instance-ids ${module.zenml_server.instance_id}"
}

output "start_command" {
  value = "aws ec2 start-instances --region ${var.aws_region} --instance-ids ${module.zenml_server.instance_id}"
}
