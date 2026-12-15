output "instance_id" {
  value = module.zenml_deployment.instance_id
}

output "private_server_url" {
  value = module.zenml_deployment.private_url
}

output "stack_name" {
  value = module.zenml_aws.stack_name
}

output "stack_id" {
  value = module.zenml_aws.stack_id
}

output "artifact_store_path" {
  value = module.zenml_aws.artifact_store_path
}

output "connect_command" {
  value = "aws ssm start-session --region ${var.aws_region} --target ${module.zenml_deployment.instance_id} --document-name AWS-StartPortForwardingSession --parameters '{\"portNumber\":[\"8080\"],\"localPortNumber\":[\"8080\"]}'"
}

output "stop_command" {
  value = "aws ec2 stop-instances --region ${var.aws_region} --instance-ids ${module.zenml_deployment.instance_id}"
}

output "start_command" {
  value = "aws ec2 start-instances --region ${var.aws_region} --instance-ids ${module.zenml_deployment.instance_id}"
}
