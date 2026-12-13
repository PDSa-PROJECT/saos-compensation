aws_region   = "eu-north-1"
project_name = "saos-zenml"

# Replace these with existing networking IDs from the same VPC and region.
vpc_id           = "vpc-REPLACE_ME"
server_subnet_id = "subnet-REPLACE_ME"
job_subnet_ids   = ["subnet-REPLACE_ME"]

server = {
  instance_type       = "t3.micro"
  image               = "zenmldocker/zenml-server:0.99.0"
  memory_mib          = 768
  disk_gib            = 30
  associate_public_ip = true
}

stack_name       = "saos-aws-jobs"
registration_url = "http://localhost:8080"

job = {
  instance_type       = "ml.m5.large"
  volume_size_gib     = 30
  max_runtime_seconds = 3600
}

source_dataset = {
  bucket = "saos-compensation-bucket-549048581262-eu-north-1-an"
  prefix = "saos_team_aws"
}
