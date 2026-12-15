data "aws_ssm_parameter" "ami" {
  name = "/aws/service/ecs/optimized-ami/amazon-linux-2023/recommended/image_id"
}

data "aws_subnet" "server" {
  id = var.subnet_id

  lifecycle {
    postcondition {
      condition     = self.vpc_id == var.vpc_id
      error_message = "The existing server subnet must belong to the selected VPC."
    }
  }
}

resource "aws_instance" "this" {
  ami                         = data.aws_ssm_parameter.ami.value
  instance_type               = var.settings.instance_type
  subnet_id                   = data.aws_subnet.server.id
  associate_public_ip_address = var.settings.associate_public_ip
  vpc_security_group_ids      = [aws_security_group.server.id]
  iam_instance_profile        = aws_iam_instance_profile.host.name
  source_dest_check           = true

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    cluster_name = aws_ecs_cluster.this.name
  })
  user_data_replace_on_change = true

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.settings.disk_gib
    encrypted             = true
    delete_on_termination = false
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  credit_specification {
    cpu_credits = "standard"
  }

  lifecycle {
    # AMI catalogue changes must not silently replace the SQLite-bearing host.
    ignore_changes = [ami]
  }

  tags = { Name = var.name_prefix }

  depends_on = [aws_iam_role_policy_attachment.host]
}
