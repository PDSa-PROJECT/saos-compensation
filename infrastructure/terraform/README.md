# Private ZenML on AWS

Two Terraform roots follow the provider-specific module layout:

```text
terraform/                    # VPC + ECS server; AWS provider 6.x
  terraform.tfvars            # region, name, network and server size/image
  modules/aws/vpc/            # host subnet, private job subnet, S3 endpoint
  modules/aws/zenml_server/   # EC2 host, ECS task/service, IAM and security groups
  stack/                     # upstream ZenML stack module; AWS provider 4.x
    terraform.tfvars         # stack name, job defaults and existing input bucket
```

There is **no backend configuration**. Each root uses its own local state by
default. State, plans, generated values and provider caches are ignored; protect
and back up state. Commit only the two reviewed, non-secret `terraform.tfvars`
files and provider lockfiles. AWS credentials come from the normal SDK chain;
the ZenML service-account key comes from `ZENML_API_KEY`.

## Architecture

- One ECS-optimized Amazon Linux 2023 x86 EC2 host, initially `t3.micro`, runs one
  `zenmldocker/zenml-server:0.99.0` container. Change `server` in the root values
  file to resize it. The initial 768 MiB container limit is a small-project
  starting point, not measured production capacity.
- SQLite and ZenML configuration live at `/var/lib/zenml` on encrypted gp3 EBS.
  Task replacement and EC2 stop/start preserve that directory. Updates stop the
  old task before starting another, avoiding concurrent SQLite writers.
- No public API ingress, SSH, load balancer or domain. The host has an ephemeral
  public IPv4 address for outbound SSM/ECS/image traffic, with no public inbound
  rule. Operators use an SSM tunnel; jobs reach port 8080 through a security-group
  reference over the VPC. HTTP is used inside that private network; the operator
  tunnel is encrypted by SSM.
- The host also performs HTTP/HTTPS NAT for the private job subnet. S3 uses a
  gateway endpoint. There is no separate NAT Gateway charge, but the micro host
  is a shared availability/throughput limit for ZenML and external job downloads.
- `stack/` uses `zenml-io/zenml-stack/aws` **2.0.12**: SageMaker orchestrator, new
  S3 artifact bucket, ECR and CodeBuild. App Runner and the step operator are
  disabled. Supplemental IAM supplies the orchestrator's missing `PassRole`
  permission and read access to the existing SAOS input prefix.

Separate roots are necessary because the upstream module requires AWS provider
4.x while the server follows the existing 6.x infrastructure pattern. The second
root also needs an activated server before its ZenML provider can connect.

## 1. Deploy the server

Requires Terraform >= 1.10, AWS CLI and the Session Manager plugin on your Mac.
Commands below run from the repository root. Edit
`infrastructure/terraform/terraform.tfvars` first; variables load automatically.

```bash
export AWS_PROFILE=marcin-saos-admin
export AWS_DEFAULT_REGION=eu-north-1

terraform -chdir=infrastructure/terraform init
terraform -chdir=infrastructure/terraform plan
terraform -chdir=infrastructure/terraform apply
terraform -chdir=infrastructure/terraform output -raw connect_command
```

Run the printed `aws ssm start-session ...` command in a separate terminal and
keep it open. It forwards local port 8080 to ZenML on the host. Initial EC2 boot,
image download and ECS placement take time; inspect `/ecs/saos-zenml` in
CloudWatch and the ECS service events if the server is not ready.

Open **http://localhost:8080**, activate the server and create its initial admin
account. No default password or API key is stored in Terraform.

Use a separate local ZenML client configuration so the existing local artifact
catalogue and `saos_team_aws` stack remain accessible through their original
configuration:

```bash
export ZENML_CONFIG_PATH="$HOME/.config/zenml-saos-aws"
uv run --no-sync zenml login http://localhost:8080
uv run --no-sync zenml service-account create saos-terraform
```

Supply the resulting service-account API key as `ZENML_API_KEY` in the terminal
used for the next stage. Do not write it into a values file. Operators need SSM
session permissions; the instance profile enables the host side of SSM only.

## 2. Register the AWS execution stack

Generate the non-secret network inputs once from the first deployment:

```bash
terraform -chdir=infrastructure/terraform output -json stack_inputs > infrastructure/terraform/stack/server.auto.tfvars.json
terraform -chdir=infrastructure/terraform/stack init
terraform -chdir=infrastructure/terraform/stack plan
terraform -chdir=infrastructure/terraform/stack apply
```

Keep the SSM tunnel open during stack operations. `registration_url` uses that
tunnel, while the registered orchestrator's `environment.ZENML_STORE_URL` uses
the private host address. Both training and processing jobs receive the private
subnet/security groups. Submission is asynchronous; warm pools are disabled.
The default CPU job has a one-hour runtime limit. GPU resource selection and
CUDA dependencies belong to the subsequent pipeline/container integration.

The upstream module creates an IAM user/access key for a self-hosted server and
stores connector credentials in ZenML and Terraform state. It also uses broad
SageMaker/Scheduler managed policies. It creates a **new output bucket**; it does
not adopt or overwrite `saos_team_aws`. The existing input prefix receives only
read permissions from our added policies.

Existing artifact UUIDs live in the original local ZenML metadata database.
Registering this stack does not migrate that catalogue. A later migration or
explicit registration must reference the already completed S3 dataset instead
of rerunning acquisition/targets. The current notebook runner still accepts only
local orchestrators, and remote image packaging, submission/status/cancellation,
artifact registration and real CPU/GPU smoke tests remain integration work.

Terraform provisions infrastructure and registers stack components. ZenML later
creates runtime SageMaker pipeline/job executions and CodeBuild builds through
its SDK; those per-run resources are not Terraform-managed deployments.

## Stop and start

When no pipeline is running, get the commands with:

```bash
terraform -chdir=infrastructure/terraform output -raw stop_command
terraform -chdir=infrastructure/terraform output -raw start_command
```

Run the printed command. There is no Auto Scaling Group to replace or restart a
stopped host. EC2 start restores the same private IP and ECS service; reconnect
the SSM tunnel. Stopping the host also disables job internet forwarding and
ZenML access. It does **not** cancel SageMaker jobs; stop those before the host.
EBS, S3, ECR and logs can still incur charges while the server is stopped. Public
IPv4 is released on stop; no Elastic IP is reserved. CPU credits use standard
mode rather than unlimited surplus billing.

## Persistence and maintenance

Use stop/start for ordinary shutdown, not `terraform destroy`. The root EBS
volume is retained on termination, but a replacement instance receives a new
disk: restore the old `/var/lib/zenml` explicitly before treating it as the same
server. Back up the directory with ZenML stopped, or use SQLite's backup API;
do not copy a live SQLite database without its transaction state. The migration
backup setting is not a periodic backup policy.

AMI catalogue changes are ignored after creation to avoid accidental host
replacement. Plan deliberate AMI/user-data changes with a backup and restore.
The pinned server version should match the project client. For teardown, remove
the execution stack while the server/tunnel is still available, then remove the
server infrastructure. Nonempty stack buckets/repositories are protected from
forced deletion; retained EBS volumes require explicit later cleanup.

## Offline verification

```bash
terraform -chdir=infrastructure/terraform fmt -check -recursive
terraform -chdir=infrastructure/terraform init -backend=false
terraform -chdir=infrastructure/terraform validate
terraform -chdir=infrastructure/terraform test
terraform -chdir=infrastructure/terraform/stack init -backend=false
terraform -chdir=infrastructure/terraform/stack validate
terraform -chdir=infrastructure/terraform/stack test
```

Both test suites mock all providers and never contact AWS or a ZenML server.
They cover private ingress/persistence/single-task updates and the supplemental
SageMaker/source-artifact permissions. Live deployment, micro-instance memory,
SSM access, NAT forwarding and job execution still require an AWS smoke test.
