module "vpc" {
  source = "./modules/aws/vpc"

  name_prefix = var.project_name
  cidr_block  = var.vpc_cidr
}

module "zenml_server" {
  source = "./modules/aws/zenml_server"

  name_prefix     = var.project_name
  vpc_id          = module.vpc.vpc_id
  subnet_id       = module.vpc.public_subnet_id
  job_subnet_cidr = module.vpc.job_subnet_cidr
  settings        = var.server
}
