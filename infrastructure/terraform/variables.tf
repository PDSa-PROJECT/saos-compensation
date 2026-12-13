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

variable "vpc_cidr" {
  type = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr)) && try(tonumber(split("/", var.vpc_cidr)[1]) >= 16 && tonumber(split("/", var.vpc_cidr)[1]) <= 24, false)
    error_message = "Use an IPv4 VPC CIDR with a prefix from /16 to /24."
  }
}

variable "server" {
  description = "The x86 ECS host and its single ZenML container; no GPU work runs here."
  type = object({
    instance_type = string
    image         = string
    memory_mib    = number
    disk_gib      = number
  })

  validation {
    condition     = var.server.memory_mib >= 512 && floor(var.server.memory_mib) == var.server.memory_mib && var.server.disk_gib >= 30 && floor(var.server.disk_gib) == var.server.disk_gib
    error_message = "Use at least 512 MiB container memory and 30 GiB disk, in whole units."
  }
}
