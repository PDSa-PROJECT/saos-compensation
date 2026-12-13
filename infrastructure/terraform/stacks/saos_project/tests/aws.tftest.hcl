mock_provider "aws" {
  mock_data "aws_region" {
    defaults = { name = "eu-north-1" }
  }
  mock_data "aws_subnet" {
    defaults = { vpc_id = "vpc-0123456789abcdef0" }
  }
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/test-role" }
  }
  mock_resource "aws_s3_bucket" {
    defaults = { arn = "arn:aws:s3:::test-bucket" }
  }
  mock_resource "aws_ecr_repository" {
    defaults = {
      arn            = "arn:aws:ecr:eu-north-1:123456789012:repository/test"
      repository_url = "123456789012.dkr.ecr.eu-north-1.amazonaws.com/test"
    }
  }
  mock_resource "aws_cloudwatch_log_group" {
    defaults = { arn = "arn:aws:logs:eu-north-1:123456789012:log-group:test" }
  }
  mock_resource "aws_codebuild_project" {
    defaults = { arn = "arn:aws:codebuild:eu-north-1:123456789012:project/test" }
  }
}

mock_provider "zenml" {
  mock_data "zenml_server" {
    defaults = {
      version           = "0.99.0"
      pro_workspace_id  = "n/a"
      pro_dashboard_url = "n/a"
    }
  }
  mock_data "zenml_service_connector" {
    defaults = { configuration = { role_arn = "arn:aws:iam::123456789012:role/stack-role" } }
  }
  mock_data "zenml_stack_component" {
    defaults = {
      configuration = {
        execution_role = "arn:aws:iam::123456789012:role/runtime-role"
        path           = "s3://test-bucket"
      }
    }
  }
}

mock_provider "random" {}

run "orchestrator_without_step_operator" {
  # All providers are mocked: apply resolves upstream computed outputs offline.
  command = apply

  module {
    source = "../../modules/zenml_aws"
  }

  variables {
    vpc_id                 = "vpc-0123456789abcdef0"
    private_server_url     = "http://10.43.0.10:8080"
    job_subnet_ids         = ["subnet-0123456789abcdef0"]
    job_security_group_ids = ["sg-0123456789abcdef0"]
  }

  assert {
    condition     = jsondecode(aws_iam_role_policy.pipeline_submission.policy).Statement[0].Resource == "arn:aws:iam::123456789012:role/runtime-role" && jsondecode(aws_iam_role_policy.pipeline_submission.policy).Statement[0].Action == "iam:PassRole"
    error_message = "Orchestrator-only submission must be able to pass the exact SageMaker runtime role."
  }

  assert {
    condition     = jsondecode(aws_iam_role_policy.source_dataset["execution"].policy).Statement[2].Action == "s3:GetObject" && jsondecode(aws_iam_role_policy.source_dataset["execution"].policy).Statement[2].Resource == "arn:aws:s3:::${var.source_dataset.bucket}/${var.source_dataset.prefix}/*"
    error_message = "Existing dataset object access must remain read-only and prefix-scoped."
  }
}
