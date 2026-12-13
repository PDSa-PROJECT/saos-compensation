# Keep ZenML unmocked: a targeted bootstrap must not configure its provider.
mock_provider "aws" {
  mock_data "aws_region" {
    defaults = { name = "eu-north-1" }
  }
  mock_data "aws_ssm_parameter" {
    defaults = { value = "ami-0123456789abcdef0" }
  }
  mock_data "aws_subnet" {
    defaults = { vpc_id = "vpc-0123456789abcdef0" }
  }
}

run "bootstrap_without_zenml_server" {
  command = plan
  plan_options {
    target = [module.zenml_deployment]
  }
  variables {
    vpc_id           = "vpc-0123456789abcdef0"
    server_subnet_id = "subnet-0123456789abcdef0"
    job_subnet_ids   = ["subnet-0123456789abcdef0"]
    registration_url = "http://127.0.0.1:1"
  }
}
