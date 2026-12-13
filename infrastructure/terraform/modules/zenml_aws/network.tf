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
