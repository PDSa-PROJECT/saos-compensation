aws_region   = "eu-north-1"
project_name = "replace-me"

# Replace these with existing networking IDs from the same VPC and region.
vpc_id           = "vpc-REPLACE_ME"
server_subnet_id = "subnet-REPLACE_ME"
job_subnet_ids   = ["subnet-REPLACE_ME"]
# Include the VPC main route table if the job subnets inherit it.
job_route_table_ids = ["rtb-REPLACE_ME"]

server = {
  instance_type       = "t3.micro"
  image               = "zenmldocker/zenml-server:0.99.0"
  memory_mib          = 768
  disk_gib            = 30
  associate_public_ip = true
}

stack_name       = "replace-me"
registration_url = "http://127.0.0.1:8080"

job = {
  instance_type       = "ml.g5.xlarge"
  volume_size_gib     = 30
  max_runtime_seconds = 3600
}

source_dataset = {
  bucket = "replace-me"
  prefix = "replace-me"
}

# Set BASAL_S3_URI to s3://<bucket>/<prefix> in the inference job.
model_assets = {
  bucket = "replace-me"
  prefix = "replace-me"
}
