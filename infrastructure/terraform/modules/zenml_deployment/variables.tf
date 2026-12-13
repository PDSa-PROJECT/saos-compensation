variable "name_prefix" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "settings" {
  type = object({
    instance_type       = string
    image               = string
    memory_mib          = number
    disk_gib            = number
    associate_public_ip = bool
  })

  validation {
    condition     = var.settings.memory_mib >= 512 && floor(var.settings.memory_mib) == var.settings.memory_mib && var.settings.disk_gib >= 30 && floor(var.settings.disk_gib) == var.settings.disk_gib
    error_message = "Use at least 512 MiB container memory and 30 GiB disk, in whole units."
  }
}
