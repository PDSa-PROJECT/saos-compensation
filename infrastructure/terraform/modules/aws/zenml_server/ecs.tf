data "aws_region" "current" {}

resource "aws_ecs_cluster" "this" {
  name = var.name_prefix
}

resource "aws_cloudwatch_log_group" "this" {
  name              = "/ecs/${var.name_prefix}"
  retention_in_days = 7
}

resource "aws_ecs_task_definition" "this" {
  family                   = var.name_prefix
  requires_compatibilities = ["EC2"]
  network_mode             = "bridge"
  execution_role_arn       = aws_iam_role.execution.arn

  volume {
    name      = "zenml"
    host_path = "/var/lib/zenml"
  }

  container_definitions = jsonencode([{
    name         = "zenml"
    image        = var.settings.image
    essential    = true
    cpu          = 256
    memory       = var.settings.memory_mib
    command      = ["uvicorn", "zenml.zen_server.zen_server_api:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
    portMappings = [{ containerPort = 8080, hostPort = 8080, protocol = "tcp" }]
    mountPoints  = [{ sourceVolume = "zenml", containerPath = "/zenml/.zenconfig", readOnly = false }]
    environment = [
      { name = "ZENML_STORE_URL", value = "sqlite:////zenml/.zenconfig/zenml.db" },
      { name = "ZENML_SERVER_AUTO_ACTIVATE", value = "0" },
      { name = "ZENML_ANALYTICS_OPT_IN", value = "false" },
      { name = "ZENML_STORE_BACKUP_STRATEGY", value = "dump-file" },
      { name = "ZENML_STORE_BACKUP_DIRECTORY", value = "/zenml/.zenconfig/migration-backup" },
    ]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.this.name
        awslogs-region        = data.aws_region.current.region
        awslogs-stream-prefix = "server"
      }
    }
  }])
}

resource "aws_ecs_service" "this" {
  name                               = var.name_prefix
  cluster                            = aws_ecs_cluster.this.id
  task_definition                    = aws_ecs_task_definition.this.arn
  launch_type                        = "EC2"
  desired_count                      = 1
  deployment_minimum_healthy_percent = 0
  deployment_maximum_percent         = 100

  depends_on = [aws_instance.this, aws_iam_role_policy.logs]
}
