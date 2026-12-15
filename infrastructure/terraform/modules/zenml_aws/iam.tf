locals {
  stack_role_arn      = module.zenml_stack.aws_service_connector.configuration["role_arn"]
  execution_role_arn  = module.zenml_stack.orchestrator.configuration["execution_role"]
  stack_role_name     = reverse(split("/", local.stack_role_arn))[0]
  execution_role_name = reverse(split("/", local.execution_role_arn))[0]
}

resource "aws_iam_role_policy" "model_assets" {
  name = "saos-model-assets"
  role = local.execution_role_name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "s3:GetObject"
      Resource = "arn:aws:s3:::${var.model_assets.bucket}/${var.model_assets.prefix}/*"
    }]
  })
}

# Upstream places PassRole in the optional step-operator policy. The orchestrator
# still needs it when that component is disabled.
resource "aws_iam_role_policy" "pipeline_submission" {
  name = "saos-pipeline-submission"
  role = local.stack_role_name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Action    = "iam:PassRole"
        Resource  = local.execution_role_arn
        Condition = { StringEquals = { "iam:PassedToService" = "sagemaker.amazonaws.com" } }
      },
      {
        Effect = "Allow"
        Action = [
          "sagemaker:UpdatePipeline", "sagemaker:ListPipelineExecutionSteps",
          "sagemaker:ListPipelineExecutions", "sagemaker:StopPipelineExecution",
          "sagemaker:StopTrainingJob", "sagemaker:StopProcessingJob",
          "sagemaker:DescribeTrainingJob", "sagemaker:DescribeProcessingJob",
        ]
        Resource = "*"
      },
    ]
  })
}

resource "aws_iam_role_policy" "source_dataset" {
  for_each = { stack = local.stack_role_name, execution = local.execution_role_name }

  name = "saos-source-dataset"
  role = each.value
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Action    = "s3:ListBucket"
        Resource  = "arn:aws:s3:::${var.source_dataset.bucket}"
        Condition = { StringLike = { "s3:prefix" = [var.source_dataset.prefix, "${var.source_dataset.prefix}/*"] } }
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetBucketLocation", "s3:GetBucketVersioning"]
        Resource = "arn:aws:s3:::${var.source_dataset.bucket}"
      },
      {
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "arn:aws:s3:::${var.source_dataset.bucket}/${var.source_dataset.prefix}/*"
      },
    ]
  })
}
