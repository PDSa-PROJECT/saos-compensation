mock_provider "aws" {
  mock_data "aws_region" {
    defaults = { region = "eu-north-1" }
  }
  mock_data "aws_ssm_parameter" {
    defaults = { value = "ami-0123456789abcdef0" }
  }
}

run "private_stoppable_server" {
  command = plan

  module {
    source = "./modules/aws/zenml_server"
  }

  variables {
    name_prefix     = "saos-test"
    vpc_id          = "vpc-0123456789abcdef0"
    subnet_id       = "subnet-0123456789abcdef0"
    job_subnet_cidr = "10.43.16.0/20"
    settings = {
      instance_type = "t3.micro"
      image         = "zenmldocker/zenml-server:0.99.0"
      memory_mib    = 768
      disk_gib      = 30
    }
  }

  assert {
    condition     = aws_vpc_security_group_ingress_rule.zenml.cidr_ipv4 == null && aws_vpc_security_group_ingress_rule.zenml.from_port == 8080 && alltrue([for rule in aws_vpc_security_group_ingress_rule.job_egress : rule.cidr_ipv4 == var.job_subnet_cidr])
    error_message = "The API must have no CIDR/public ingress; forwarding must be limited to the job subnet."
  }

  assert {
    condition     = alltrue([for disk in aws_instance.this.root_block_device : disk.encrypted && !disk.delete_on_termination]) && aws_instance.this.source_dest_check == false
    error_message = "The metadata disk must survive termination and the host must support job forwarding."
  }

  assert {
    condition     = aws_ecs_service.this.desired_count == 1 && aws_ecs_service.this.deployment_maximum_percent == 100 && aws_ecs_service.this.deployment_minimum_healthy_percent == 0
    error_message = "SQLite must have a single task, with stop-before-start updates on the fixed host port."
  }
}
