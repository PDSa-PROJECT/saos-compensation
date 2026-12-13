# The same stoppable host provides outbound access for private SageMaker jobs.
resource "aws_route" "job_egress" {
  route_table_id         = module.vpc.job_route_table_id
  destination_cidr_block = "0.0.0.0/0"
  network_interface_id   = module.zenml_server.network_interface_id
}
