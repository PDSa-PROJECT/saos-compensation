module "zenml_deployment" {
  source = "../../modules/zenml_deployment"

  name_prefix = var.project_name
  vpc_id      = var.vpc_id
  subnet_id   = var.server_subnet_id
  settings    = var.server
}

module "zenml_aws" {
  source = "../../modules/zenml_aws"

  stack_name             = var.stack_name
  vpc_id                 = var.vpc_id
  private_server_url     = module.zenml_deployment.private_url
  job_subnet_ids         = var.job_subnet_ids
  job_route_table_ids    = var.job_route_table_ids
  job_security_group_ids = [module.zenml_deployment.job_security_group_id]
  job                    = var.job
  source_dataset         = var.source_dataset
  model_assets           = var.model_assets
}
