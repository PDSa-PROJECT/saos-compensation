variable "vpc_id" {
  type = string
}

variable "private_server_url" {
  description = "VPC address for jobs; never the operator's localhost tunnel."
  type        = string

  validation {
    condition     = can(regex("^http://[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+:8080$", var.private_server_url)) && !startswith(var.private_server_url, "http://127.")
    error_message = "Use the private_server_url output of the server root, not a localhost tunnel address."
  }
}

variable "job_subnet_ids" {
  type = list(string)

  validation {
    condition     = length(var.job_subnet_ids) > 0
    error_message = "At least one private job subnet is required."
  }
}

variable "job_security_group_ids" {
  type = list(string)

  validation {
    condition     = length(var.job_security_group_ids) > 0
    error_message = "At least one job security group is required."
  }
}

variable "job_route_table_ids" {
  description = "Effective route tables for all job subnets, including the main table when implicitly associated."
  type        = list(string)

  validation {
    condition     = length(var.job_route_table_ids) > 0 && alltrue([for id in var.job_route_table_ids : can(regex("^rtb-[0-9a-f]+$", id))])
    error_message = "Supply the existing route table IDs used by the job subnets."
  }
}

variable "model_assets" {
  description = "Existing S3 model root containing <model>/<revision>/ snapshots and manifests."
  type = object({
    bucket = string
    prefix = string
  })

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]+$", var.model_assets.bucket)) && can(regex("^[A-Za-z0-9_/-]+$", var.model_assets.prefix)) && !startswith(var.model_assets.prefix, "/") && !endswith(var.model_assets.prefix, "/")
    error_message = "Use a bucket name and a nonempty prefix without wildcards or leading/trailing slashes."
  }
}

variable "stack_name" {
  type = string
}

variable "job" {
  description = "Default job resources; GPU stages override the instance through pipeline settings."
  type = object({
    instance_type       = string
    volume_size_gib     = number
    max_runtime_seconds = number
  })

  validation {
    condition     = var.job.max_runtime_seconds >= 60 && floor(var.job.max_runtime_seconds) == var.job.max_runtime_seconds && var.job.volume_size_gib >= 1 && floor(var.job.volume_size_gib) == var.job.volume_size_gib
    error_message = "Use whole-unit values: at least 60 seconds runtime and 1 GiB storage."
  }
}

variable "source_dataset" {
  description = "Existing input-only dataset location; this stack does not own or modify the bucket."
  type = object({
    bucket = string
    prefix = string
  })

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]+$", var.source_dataset.bucket)) && can(regex("^[A-Za-z0-9_/-]+$", var.source_dataset.prefix)) && !startswith(var.source_dataset.prefix, "/") && !endswith(var.source_dataset.prefix, "/")
    error_message = "Use a bucket name and a nonempty prefix without wildcards or leading/trailing slashes."
  }
}
