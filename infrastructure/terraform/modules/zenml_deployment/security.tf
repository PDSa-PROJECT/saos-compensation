resource "aws_security_group" "server" {
  name_prefix = "${var.name_prefix}-server-"
  description = "Private ZenML; administration uses SSM."
  vpc_id      = var.vpc_id
}

resource "aws_security_group" "jobs" {
  name_prefix = "${var.name_prefix}-jobs-"
  description = "Private SageMaker job interfaces."
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "zenml" {
  security_group_id            = aws_security_group.server.id
  referenced_security_group_id = aws_security_group.jobs.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
}

resource "aws_vpc_security_group_ingress_rule" "job_peers" {
  security_group_id            = aws_security_group.jobs.id
  referenced_security_group_id = aws_security_group.jobs.id
  ip_protocol                  = "-1"
}

resource "aws_vpc_security_group_egress_rule" "outbound" {
  for_each = { server = aws_security_group.server.id, jobs = aws_security_group.jobs.id }

  security_group_id = each.value
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}
