aws_region   = "eu-north-1"
project_name = "saos-zenml"
vpc_cidr     = "10.43.0.0/16"

server = {
  instance_type = "t3.micro"
  image         = "zenmldocker/zenml-server:0.99.0"
  memory_mib    = 768
  disk_gib      = 30
}
