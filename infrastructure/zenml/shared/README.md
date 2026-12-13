# Private AWS tracking setup

The [Terraform guide](../../terraform/README.md) defines a private ECS-hosted ZenML server on one stoppable EC2 micro instance, persistent SQLite, SSM access, and a SageMaker execution stack using the upstream ZenML module. `stacks/saos_project/main.tf` instantiates `modules/zenml_deployment` and `modules/zenml_aws` using existing VPC/subnets. Non-secret values are supplied in that stack's `terraform.tfvars`; no backend configuration is included.

Infrastructure has offline validation only. Existing local tracking remains independent; metadata/artifact migration, remote pipeline packaging and runner integration are still required before running the current notebooks against the AWS orchestrator.
