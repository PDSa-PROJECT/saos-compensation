data "aws_region" "current" {}

data "aws_route_table" "jobs" {
  for_each       = toset(var.job_route_table_ids)
  route_table_id = each.value

  lifecycle {
    postcondition {
      condition     = self.vpc_id == var.vpc_id
      error_message = "Job route tables must belong to the selected VPC."
    }
  }
}

resource "aws_vpc_endpoint" "s3" {
  vpc_id            = var.vpc_id
  service_name      = "com.amazonaws.${data.aws_region.current.name}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [for table in data.aws_route_table.jobs : table.id]
}

data "aws_subnet" "jobs" {
  for_each = toset(var.job_subnet_ids)
  id       = each.value

  lifecycle {
    postcondition {
      condition     = self.vpc_id == var.vpc_id
      error_message = "Existing job subnets must belong to the selected VPC."
    }
  }
}
