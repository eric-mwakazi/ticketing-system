# Infra / Provision
## Notes
- Ensure Git is configured correctly for line endings to avoid issues with LF/CRLF.

### Configure Git
*Run this on your Linux machine:*
```bash
git config --global core.autocrlf input
git config --global core.eol lf
```
*For Windows contributors, recommend:*
```bash
git config --global core.autocrlf true
```
Terraform for the backend's file storage. It creates:

- A **private S3 bucket** for ticket attachments: all public access blocked,
  ACLs disabled, encrypted at rest (SSE-S3), HTTPS-only, versioning on (old
  versions expire after 30 days), and unfinished multipart uploads cleaned up
  after 7 days.
- A second **log bucket** (`<bucket>-logs`) that receives S3 server access
  logs for the attachments bucket, kept for 90 days. It is private,
  encrypted and HTTPS-only too.
- **SSM Parameter Store** parameters the backend reads at runtime, all stored
  as SecureString: `S3_BUCKET`, `S3_REGION`, `S3_PRESIGN_EXPIRE_MINUTES`, plus
  `S3_URL` (the bucket's regional URL, stored for reference).
- An **IAM policy** for the backend with the minimum it needs:
  `s3:PutObject` and `s3:GetObject` on the bucket, and `ssm:GetParameters` on
  the parameters under the prefix.
- Optionally (`create_app_access_key`, off by default) an **IAM user with an
  access key**, with that policy attached. The key is stored in Parameter
  Store as `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY` (both SecureString),
  which the backend reads and uses to sign S3 requests. See
  [Access key tradeoffs](#access-key-tradeoffs).

## Prerequisites

- Terraform >= 1.5
- AWS CLI v2, logged in (see below)
- AWS credentials with permission to create the resources above

## Log in with the AWS CLI

Terraform and the backend (when run locally) use the same AWS credentials as
the AWS CLI.

### Install the AWS CLI v2 (Linux x86_64)

```bash
sudo apt update
sudo apt install -y curl unzip
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip -o awscliv2.zip
sudo ./aws/install --update
aws --version
```

Other platforms: see the
[AWS CLI install guide](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html).
Then pick one of the two ways below to log in.

### Option 1: IAM Identity Center (SSO), recommended

Short-lived credentials, no keys on disk.

```bash
aws configure sso
```

You are asked for:

| Prompt | Value |
| ------ | ----- |
| SSO session name | any name, e.g. `ticketing` |
| SSO start URL | your portal URL, e.g. `https://<id>.awsapps.com/start` |
| SSO region | the region where Identity Center is set up |
| SSO registration scopes | press Enter for the default (`sso:account:access`) |

**Where to find the start URL and region:** in the AWS console open
**IAM Identity Center**, switch to the region where it is enabled, and look
under **Dashboard → Settings summary** for the **AWS access portal URL** and
**Region**. If you are not an admin, the URL is in the AWS invitation email, or
ask whoever manages the account. If Identity Center is not enabled (common for
a single personal account), use Option 2.

A browser opens to approve the login. Back in the terminal, choose the AWS
account and role, then a default region and output format, and give the
profile a name (e.g. `ticketing-dev`).

Use it:

```bash
aws sso login --profile ticketing-dev      # repeat when the session expires
export AWS_PROFILE=ticketing-dev
```

### Option 2: IAM user access keys

**Create the keys** (the secret is shown only once):

1. In the AWS console open **IAM → Users**. If you have no user yet, click
   **Create user**, name it (e.g. `terraform-admin`) and attach a policy
   (`AdministratorAccess` is fine for a sandbox account).
2. Open the user, then the **Security credentials** tab.
3. Under **Access keys** click **Create access key**, choose **Command Line
   Interface (CLI)**, tick the confirmation box and continue.
4. Click **Create access key**. Copy the **Access key ID** (`AKIA...`) and the
   **Secret access key**, or download the `.csv`. You cannot view the secret
   again; if you lose it, delete the key and create a new one.

Do not create keys for the root user. Create an IAM user first. A user can
have at most two access keys. If you cannot create a user or key, ask the
account admin for one or for SSO access.

**Configure the CLI:**

```bash
aws configure --profile ticketing-dev
```

Enter the access key ID, secret access key, default region (e.g. `us-east-1`)
and output format (`json`). Keys are saved in `~/.aws/credentials`. Use keys
only if SSO is not available, never commit or share them, and rotate them
regularly.

```bash
export AWS_PROFILE=ticketing-dev
```

### Check that you are logged in

```bash
aws sts get-caller-identity
```

It should print your account ID and the role or user ARN. If it fails with
`ExpiredToken` or `Unable to locate credentials`, run `aws sso login` again
(SSO) or re-check `aws configure` (keys).

### Log out

```bash
aws sso logout          # SSO
unset AWS_PROFILE
```

### Permissions needed

To run this Terraform your identity needs to create and manage S3 buckets,
SSM parameters and IAM policies in the account. A quick way to try it in a
sandbox account is `AdministratorAccess`; use something narrower for shared
or production accounts.

## Usage

```bash
cd Infra/Provision
cp terraform.tfvars.example terraform.tfvars   # then edit
terraform init
terraform plan
terraform apply
```

## Variables

| Name | Default | Description |
| ---- | ------- | ----------- |
| `aws_region` | `us-east-1` | Region for the bucket and parameters |
| `project` | `ticketing` | Used in names and tags |
| `environment` | `dev` | Used in names and tags |
| `bucket_name` | `<project>-<environment>-attachments-<account id>` | Override the bucket name (must be globally unique) |
| `presign_expire_minutes` | `15` | Lifetime of presigned download URLs |
| `ssm_parameter_prefix` | `/ticketing` | Parameter Store path; a trailing `/` is ignored |
| `force_destroy` | `true` | Let `terraform destroy` empty and delete the buckets. Intentionally enabled for this disposable demo environment (see [Destroying](#destroying)) |
| `abort_incomplete_upload_days` | `7` | Clean up unfinished multipart uploads |
| `noncurrent_version_days` | `30` | Delete old object versions this long after they are replaced or deleted |
| `access_log_retention_days` | `90` | Delete S3 access logs after this long |
| `create_app_access_key` | `false` | Create an IAM user and access key for the backend and store it in Parameter Store. Not needed with an AWS profile (local) or an IAM role (EC2) |

## Connect the backend

Full guide for local development and EC2: [CONNECTING.md](CONNECTING.md).

After `terraform apply`, print the values to use:

```bash
terraform output -raw backend_env
```

Put them in the backend's `.env` (or its real environment). Example:

```
AWS_REGION=us-east-1
SSM_PARAMETER_PREFIX=/ticketing
```

The backend then loads `S3_BUCKET`, `S3_REGION`, `S3_PRESIGN_EXPIRE_MINUTES`
and, when the key was created, `S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY` from
Parameter Store. `S3_URL` is stored there too (the bucket's regional URL) for
reference; the backend builds object URLs itself and does not read it.

`AWS_REGION` itself cannot come from Parameter Store, because the backend
needs it to reach Parameter Store in the first place.

To skip Parameter Store, use the direct values instead and put them in `.env`:

```bash
terraform output -raw backend_env_direct
```

Then:

1. Attach the `app_policy_arn` policy to the role the backend runs as
   (ECS task role, EC2 instance profile, ...). For local development your own
   AWS profile (`AWS_PROFILE`) must be allowed to read the parameters and use
   the bucket.
2. Restart the backend, because it caches settings in memory.

```bash
terraform output s3_url
terraform output app_policy_arn
```

## Access key tradeoffs

Storing the S3 key in Parameter Store does not remove the need for a first
credential: **reading Parameter Store itself needs AWS credentials.** On a
server with an IAM role (EC2, ECS, Lambda) the role covers this and no keys
are needed at all, so leave `create_app_access_key` at its default of `false`.
On a laptop
you still have to give the backend one credential to reach Parameter Store:
log in with `AWS_PROFILE`, or put `AWS_ACCESS_KEY_ID` and
`AWS_SECRET_ACCESS_KEY` in `.env`. Once it can read Parameter Store, it uses
the stored key for S3.

Risks to know about:

- The secret access key is stored in the **Terraform state** in plain text
  (and in the SecureString parameter). Keep state private, ideally in an
  encrypted remote backend with restricted access. The local
  `terraform.tfstate` is git-ignored; never commit or share it.
- Anyone who can read `/<prefix>/S3_SECRET_ACCESS_KEY` can use the key. The
  backend policy allows reading the parameters, so the key can read its own
  secret. Keep the policy attached to as few identities as possible.
- Long-lived keys should be rotated. To rotate:
  `terraform apply -replace='aws_iam_access_key.app[0]'`, then restart the
  backend (it caches settings in memory).
- `terraform destroy` removes the IAM user, key and parameters.

## Nightly stop and morning start
`vm-schedule.tf` creates two EventBridge Scheduler schedules that stop the VM at 17:00 and start it at 09:00
East Africa Time, every day. No plugin is needed, and the schedule runs in AWS so it can start a stopped VM.

- Turn it off with `enable_vm_schedule = false`. Change times with `vm_stop_cron`, `vm_start_cron` and
  `vm_schedule_timezone` (see `terraform.tfvars.example`).
- The Elastic IP and the disk are kept, so the address and data stay the same. Docker and nginx start on boot.
- While stopped, the app, monitoring and CI/CD deploys are off. Allow a few minutes after 09:00 for the containers.
- Cost: the scheduler is free at this volume. Stopping 16 hours a day saves roughly $5 a month on a t3.micro.
- Email: set `vm_notification_email` and apply. You get an email when the VM starts stopping and when it is
  running again, including manual stops. Accept the AWS confirmation email once, or nothing is delivered.
  "Running" means EC2 has booted. The app takes a few more minutes to answer while Docker starts the containers.
- Test it without waiting: `aws ec2 stop-instances --instance-ids <id>` then `start-instances`, or edit the cron
  to a time a few minutes ahead and apply.

## Destroying

This environment is disposable, so `force_destroy` defaults to `true`: `terraform destroy` is meant to
remove everything the stack created, including every object, noncurrent version, delete marker and
access log. Leaving the default at `false` would make destroy fail with `BucketNotEmpty` as soon as a
test upload or an old version existed, leaving a bucket and billable objects behind. The bucket name
embeds the AWS account ID and every resource is tagged with `project`/`environment`, so the blast radius
is limited to this stack.

The trade-off is that destroy is irreversible: deleted objects cannot be recovered. That is acceptable
for this take-home environment, which holds no real user data. It is **not** a safe default for a
production bucket. For real data, set `force_destroy = false` (or set `prevent_destroy` on the buckets),
keep backups, and use remote state.

`terraform destroy` also deletes the region's default VPC with its subnets, internet gateway and DHCP
options (`default-vpc.tf`), and `terraform apply` creates it again when it is missing. Destroy needs the
AWS CLI logged in, because a short script removes the parts the provider does not. Do not use this in a
region where anything else runs in the default VPC.

Because the flag is already `true` in `variables.tf`, a plain `terraform destroy` empties the buckets
first. To temporarily disable that, set `force_destroy = false` in `terraform.tfvars`, run
`terraform apply` (the flag is stored in state), then destroy — but note that destroy will then fail
while any object or version remains.

If you prefer to make the destructive choice explicit rather than a default, set `force_destroy = false`
in `variables.tf` and `force_destroy = true` in `terraform.tfvars`. Apply the flag before destroying,
because `terraform destroy` uses the value saved in state.

To empty the buckets yourself instead, use `aws s3 rm s3://<bucket> --recursive` and remove old versions
before running `terraform destroy`.

## Notes

- State is stored locally by default and is git-ignored. Use a remote backend
  (example in `versions.tf`) before sharing this with a team.
- `.terraform.lock.hcl` should be committed. `terraform.tfvars` should not.
- Changing `presign_expire_minutes` updates the parameter. The backend caches
  settings in memory, so restart it afterwards.
- Everything is created in one region. Presigned URLs from a role stop
  working when that role's temporary credentials expire, even if the URL's own
  expiry is later.
