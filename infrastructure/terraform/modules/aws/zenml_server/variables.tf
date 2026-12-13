variable "name_prefix" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "job_subnet_cidr" {
  type = string
}

variable "settings" {
  type = object({
    instance_type = string
    image         = string
    memory_mib    = number
    disk_gib      = number
  })
}
