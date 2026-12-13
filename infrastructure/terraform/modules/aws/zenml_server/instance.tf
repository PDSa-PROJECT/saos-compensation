data "aws_ssm_parameter" "ami" {
  name = "/aws/service/ecs/optimized-ami/amazon-linux-2023/recommended/image_id"
}

resource "aws_instance" "this" {
  ami                         = data.aws_ssm_parameter.ami.value
  instance_type               = var.settings.instance_type
  subnet_id                   = var.subnet_id
  associate_public_ip_address = true
  vpc_security_group_ids      = [aws_security_group.server.id]
  iam_instance_profile        = aws_iam_instance_profile.host.name
  source_dest_check           = false

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    cluster_name    = aws_ecs_cluster.this.name
    job_subnet_cidr = var.job_subnet_cidr
  })
  user_data_replace_on_change = true

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.settings.disk_gib
    encrypted             = true
    delete_on_termination = false
  }

  metadata_options {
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
