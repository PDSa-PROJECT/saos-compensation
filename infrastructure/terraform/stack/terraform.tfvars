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
