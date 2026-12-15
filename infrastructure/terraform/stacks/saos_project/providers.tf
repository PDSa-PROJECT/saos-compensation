provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project   = var.project_name
      ManagedBy = "Terraform"
    }
  }
}

# ZENML_API_KEY supplies the service-account key without a variable/state input.
provider "zenml" {
  server_url = var.registration_url
}
