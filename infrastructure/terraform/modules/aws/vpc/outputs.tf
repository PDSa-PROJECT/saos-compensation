output "vpc_id" {
  value = aws_vpc.this.id
}

output "public_subnet_id" {
  value      = aws_subnet.public.id
  depends_on = [aws_route.internet, aws_route_table_association.public]
}

output "job_subnet_id" {
  value = aws_subnet.jobs.id
}

output "job_subnet_cidr" {
  value = aws_subnet.jobs.cidr_block
}

output "job_route_table_id" {
  value = aws_route_table.jobs.id
}
