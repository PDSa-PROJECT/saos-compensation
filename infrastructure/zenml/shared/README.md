# Private AWS tracking setup

The [Terraform guide](../../terraform/README.md) defines a private ECS-hosted ZenML server on one stoppable EC2 micro instance, persistent SQLite, SSM access, and a separately registered SageMaker execution stack using the upstream ZenML module. Non-secret values are supplied in the two roots' `terraform.tfvars` files; no backend configuration is included.

Infrastructure has offline validation only. Existing local tracking remains independent; metadata/artifact migration, remote pipeline packaging and runner integration are still required before running the current notebooks against the AWS orchestrator.
