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

variables {
  name_prefix = "saos-test"
  vpc_id      = "vpc-0123456789abcdef0"
  subnet_id   = "subnet-0123456789abcdef0"
  settings = {
    instance_type       = "t3.micro"
    image               = "zenmldocker/zenml-server:0.99.0"
    memory_mib          = 768
    disk_gib            = 30
    associate_public_ip = true
  }
}

run "reject_other_vpc" {
  command = plan
  module {
    source = "../../modules/zenml_deployment"
  }
  variables {
    vpc_id = "vpc-fffffffffffffffff"
  }
  expect_failures = [data.aws_subnet.server]
}

run "private_stoppable_server" {
  command = plan

  module {
    source = "../../modules/zenml_deployment"
  }

  variables {
    name_prefix = "saos-test"
    vpc_id      = "vpc-0123456789abcdef0"
    subnet_id   = "subnet-0123456789abcdef0"
    settings = {
      instance_type       = "t3.micro"
      image               = "zenmldocker/zenml-server:0.99.0"
      memory_mib          = 768
      disk_gib            = 30
      associate_public_ip = true
    }
  }

  assert {
    condition     = aws_vpc_security_group_ingress_rule.zenml.cidr_ipv4 == null && aws_vpc_security_group_ingress_rule.zenml.from_port == 8080
    error_message = "The API must have no CIDR/public ingress."
  }

  assert {
    condition     = alltrue([for disk in aws_instance.this.root_block_device : disk.encrypted && !disk.delete_on_termination]) && aws_instance.this.source_dest_check
    error_message = "The metadata disk must survive termination and the host must not act as a router."
  }

  assert {
    condition     = aws_ecs_service.this.desired_count == 1 && aws_ecs_service.this.deployment_maximum_percent == 100 && aws_ecs_service.this.deployment_minimum_healthy_percent == 0
    error_message = "SQLite must have a single task, with stop-before-start updates on the fixed host port."
  }
}
