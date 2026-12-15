module "zenml_stack" {
  source  = "zenml-io/zenml-stack/aws"
  version = "2.0.12"

  zenml_stack_name          = var.stack_name
  orchestrator              = "sagemaker"
  enable_container_registry = true
  enable_image_builder      = true
  enable_step_operator      = false
  enable_deployer           = false
  s3_force_destroy          = false
  ecr_force_delete          = false

  orchestrator_config = {
    synchronous                  = "false"
    use_training_step            = "true"
    instance_type                = var.job.instance_type
    volume_size_in_gb            = tostring(var.job.volume_size_gib)
    max_runtime_in_seconds       = tostring(var.job.max_runtime_seconds)
    keep_alive_period_in_seconds = "0"
    estimator_args = jsonencode({
      subnets            = [for id in var.job_subnet_ids : data.aws_subnet.jobs[id].id]
      security_group_ids = var.job_security_group_ids
    })
    processor_args = jsonencode({
      network_config = {
        subnets            = [for id in var.job_subnet_ids : data.aws_subnet.jobs[id].id]
        security_group_ids = var.job_security_group_ids
      }
    })
    environment = jsonencode({
      ZENML_STORE_URL = var.private_server_url
    })
  }
}
