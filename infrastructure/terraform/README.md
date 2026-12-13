# Private ZenML on AWS

```text
modules/
  zenml_deployment/       # stoppable EC2 micro host, ECS, security groups and IAM
  zenml_aws/              # zenml-io/zenml-stack/aws 2.0.12 and supplemental IAM
stacks/
  saos_project/
    main.tf              # instantiates both modules
    providers.tf
    variables.tf
    terraform.tfvars     # reviewed non-secret deployment values
```

`stacks/saos_project` is the only Terraform root and uses AWS provider 4.x,
compatible with the upstream module. There is no backend configuration; state
is local by default. Keep state protected and backed up: the upstream module
creates self-hosted connector access keys stored in state and ZenML.

## Existing network and configuration

Edit `stacks/saos_project/terraform.tfvars`. Replace the VPC, server subnet and
job subnet placeholders with existing IDs in `eu-north-1`. Subnet membership in
the selected VPC is checked. This stack manages security groups, but creates no
VPC, subnets, routes, NAT or endpoints.

The host needs outbound connectivity to SSM, ECS, CloudWatch and Docker Hub.
The default `associate_public_ip = true` requires a server subnet with an
existing Internet Gateway route. Set it to `false` when using a private subnet
with existing outbound connectivity. SageMaker job subnets need their own
working egress (such as an existing NAT) for AWS services and downloads;
SageMaker job interfaces do not gain internet access from a public-subnet route
alone. VPC routing and network ACLs must allow jobs to reach the host on 8080.

## First deployment

Requires Terraform >= 1.10, AWS CLI and the Session Manager plugin. From the
repository root, use your normal AWS credentials/profile:

```bash
terraform -chdir=infrastructure/terraform/stacks/saos_project init
terraform -chdir=infrastructure/terraform/stacks/saos_project plan -target=module.zenml_deployment
terraform -chdir=infrastructure/terraform/stacks/saos_project apply -target=module.zenml_deployment
terraform -chdir=infrastructure/terraform/stacks/saos_project output -raw connect_command
```

Targeting is a one-time bootstrap: the upstream module requires an activated
server before its provider can register the AWS stack. Subsequent operations
use the full root. Run the printed SSM command in another terminal and keep it
open. Wait for EC2 bootstrap and ECS placement, then open http://localhost:8080
and activate ZenML with your initial administrator account. Check ECS events and
the `/ecs/saos-zenml` CloudWatch log group if startup fails.

Use a separate local client configuration for the hosted catalogue:

```bash
export ZENML_CONFIG_PATH="$HOME/.config/zenml-saos-aws"
uv run --no-sync zenml login http://localhost:8080
uv run --no-sync zenml service-account create saos-terraform
```

Supply the service-account API key through `ZENML_API_KEY`, then register the
execution stack with the tunnel running:

```bash
terraform -chdir=infrastructure/terraform/stacks/saos_project plan
terraform -chdir=infrastructure/terraform/stacks/saos_project apply
```

`main.tf` passes the deployment's private URL and job security group directly
to `zenml_aws`. Terraform connects through `registration_url`; jobs receive the
private address through `ZENML_STORE_URL`. The upstream module provisions
SageMaker, a new S3 artifact bucket, ECR and CodeBuild. App Runner and the step
operator are disabled. Supplemental policies grant the missing orchestrator
`PassRole` permission and read access to the existing SAOS input prefix.
Job submission is asynchronous, warm pools are disabled, and default CPU jobs
have a one-hour runtime limit.

## Server operation

One ECS task runs ZenML 0.99.0 on a standalone `t3.micro`, with a 768 MiB
container limit. Micro-instance capacity still needs live verification. The API
has security-group-only ingress from jobs; operators use SSM. HTTP stays on the
private network, with SSM encrypting the operator tunnel. No SSH or public API
ingress is configured.

Get the EC2 stop/start commands with:

```bash
terraform -chdir=infrastructure/terraform/stacks/saos_project output -raw stop_command
terraform -chdir=infrastructure/terraform/stacks/saos_project output -raw start_command
```

Run the printed command after finishing or cancelling active jobs. There is no
Auto Scaling Group to restart the host. Stopping EC2 disables ZenML but does not
cancel SageMaker jobs. On start, the private IP and ECS service are retained;
reconnect the tunnel. Storage and logs can still incur charges while stopped.

SQLite/configuration persist in `/var/lib/zenml` on encrypted retained EBS.
ECS updates stop the old task first. Stop/start preserves data, but replacing
the instance creates a fresh disk: explicitly restore the retained data before
using it as the same server. Back up with ZenML stopped or SQLite's backup API.
The migration backup setting is not a periodic backup policy. AMI catalogue
changes are ignored to prevent automatic replacement; plan upgrades explicitly.
For teardown, destroy `module.zenml_aws` first while ZenML and the tunnel are
available, then destroy the remaining root. Nonempty buckets/repositories are
protected from forced deletion; retained EBS needs explicit later cleanup.

## Verification and remaining integration

```bash
terraform -chdir=infrastructure/terraform fmt -check -recursive
terraform -chdir=infrastructure/terraform/stacks/saos_project init -backend=false
terraform -chdir=infrastructure/terraform/stacks/saos_project validate
terraform -chdir=infrastructure/terraform/stacks/saos_project test
```

Offline tests cover private ingress, retained storage, single-task updates,
subnet/VPC mismatch rejection and supplemental IAM. AWS is mocked. The
bootstrap test leaves ZenML unmocked at an unreachable URL to verify that the
targeted plan does not require the server. No live AWS deployment is verified.

Existing artifact UUIDs remain in the original local ZenML catalogue; registering
the new stack does not migrate them. Hosted artifact registration, remote
Linux/CUDA packaging and notebook submission remain follow-up work. The current
runner supports local orchestrators. ZenML creates runtime SageMaker jobs and
CodeBuild builds later; Terraform manages the supporting infrastructure.
