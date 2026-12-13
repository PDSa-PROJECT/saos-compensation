output "stack_name" {
  value = module.zenml_stack.zenml_stack_name
}

output "stack_id" {
  value = module.zenml_stack.zenml_stack_id
}

output "artifact_store_path" {
  value = module.zenml_stack.artifact_store.configuration["path"]
}

output "private_server_url" {
  value = var.private_server_url
}
