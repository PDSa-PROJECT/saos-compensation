data "aws_availability_zones" "available" {
  state = "available"

  filter {
    name   = "opt-in-status"
    values = ["opt-in-not-required", "opted-in"]
  }
}

resource "aws_vpc" "this" {
  cidr_block           = var.cidr_block
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = "${var.name_prefix}-vpc" }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.this.id
  availability_zone       = sort(data.aws_availability_zones.available.names)[0]
  cidr_block              = cidrsubnet(var.cidr_block, 4, 0)
  map_public_ip_on_launch = false

  tags = { Name = "${var.name_prefix}-host" }
}

resource "aws_subnet" "jobs" {
  vpc_id                  = aws_vpc.this.id
  availability_zone       = aws_subnet.public.availability_zone
  cidr_block              = cidrsubnet(var.cidr_block, 4, 1)
  map_public_ip_on_launch = false

  tags = { Name = "${var.name_prefix}-jobs" }
}
