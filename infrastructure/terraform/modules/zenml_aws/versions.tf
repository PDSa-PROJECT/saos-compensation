terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 4.0"
    }
    zenml = {
      source  = "zenml-io/zenml"
      version = "~> 3.1"
    }
  }
}
