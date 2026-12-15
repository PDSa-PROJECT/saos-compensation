variable "aws_region" {
  type = string
}

variable "project_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,30}$", var.project_name))
    error_message = "Use 3–31 lowercase letters, digits or hyphens, starting with a letter."
  }
}

variable "vpc_id" {
  description = "Existing VPC; this stack adds an S3 gateway endpoint to the supplied job route tables."
  type        = string

  validation {
    condition     = can(regex("^vpc-[0-9a-f]+$", var.vpc_id))
    error_message = "Set the existing VPC ID in terraform.tfvars."
  }
}

variable "server_subnet_id" {
  description = "Existing subnet with outbound access for SSM, ECS and image downloads."
  type        = string

  validation {
    condition     = can(regex("^subnet-[0-9a-f]+$", var.server_subnet_id))
    error_message = "Set the existing server subnet ID in terraform.tfvars."
  }
}

variable "job_subnet_ids" {
  description = "Existing job subnets with access to ZenML, AWS services and required downloads."
  type        = list(string)

  validation {
    condition     = length(var.job_subnet_ids) > 0 && alltrue([for id in var.job_subnet_ids : can(regex("^subnet-[0-9a-f]+$", id))])
    error_message = "Set at least one existing job subnet ID in terraform.tfvars."
  }
}

variable "server" {
  type = object({
    instance_type       = string
    image               = string
    memory_mib          = number
    disk_gib            = number
    associate_public_ip = bool
  })
}

variable "stack_name" {
  type = string
}

variable "registration_url" {
  description = "Address reachable by Terraform through the SSM tunnel."
  type        = string
}

variable "job" {
  type = object({
    instance_type       = string
    volume_size_gib     = number
    max_runtime_seconds = number
  })
}

variable "source_dataset" {
  type = object({
    bucket = string
    prefix = string
  })
}

variable "job_route_table_ids" {
  description = "Existing effective route tables for every job subnet."
  type        = list(string)
}

variable "model_assets" {
  description = "Existing bucket and prefix used as the BASAL_S3_URI root."
  type = object({
    bucket = string
    prefix = string
  })
}
