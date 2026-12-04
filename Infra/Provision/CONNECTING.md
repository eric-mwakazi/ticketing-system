# Connecting the backend to S3 and Parameter Store

How the backend reaches AWS locally and on EC2, and what the Terraform in this
folder sets up for it.

## How it works

The backend needs two separate things from AWS:

1. **Settings** (bucket name, region, URL expiry): read from SSM Parameter
   Store under `SSM_PARAMETER_PREFIX` (for example `/ticketing`). If a value is
   not there, it falls back to `.env`, then to a default.
2. **Credentials** to call both Parameter Store and S3. The backend never
   stores AWS credentials of its own; it uses the standard AWS lookup, in this
   order:
   1. `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` environment variables
   2. the profile named by `AWS_PROFILE`, or the `default` profile in `~/.aws`
   3. an IAM role attached to the machine (EC2 instance profile)

Two environment variables must always be set, because they are needed before
Parameter Store can be read: `AWS_REGION` and `SSM_PARAMETER_PREFIX`.

| | Local development | EC2 |
| --- | --- | --- |
| Credentials | your AWS CLI profile (`AWS_PROFILE`) | IAM role (instance profile) |
| `.env` needs | `AWS_REGION`, `SSM_PARAMETER_PREFIX` (+ `AWS_PROFILE` if not `default`) | `AWS_REGION`, `SSM_PARAMETER_PREFIX` |
| Keys stored anywhere | no | no |
| `create_app_access_key` | leave `false` (default) | leave `false` (default) |

> **Important:** if the parameters `S3_ACCESS_KEY_ID` and
> `S3_SECRET_ACCESS_KEY` exist in Parameter Store (or in `.env`), the backend
> uses those static keys for S3 instead of the role or profile. They are only
> created when `create_app_access_key = true`, which is off by default.

## Local development

1. **Log in with the AWS CLI** and confirm it works. See
   [README.md](README.md#log-in-with-the-aws-cli).
   ```bash
   aws sts get-caller-identity --profile ticketing-dev
   ```
2. **Check the parameters are readable** in the region you deployed to:
   ```bash
   aws ssm get-parameters-by-path --path /ticketing \
     --region us-east-1 --profile ticketing-dev \
     --query 'Parameters[].Name' --output text
   ```
   You should see `S3_BUCKET`, `S3_REGION`, `S3_PRESIGN_EXPIRE_MINUTES` and
   `S3_URL`.
3. **Set the backend's `.env`** (`be/.env`):
   ```
   AWS_REGION=us-east-1
   SSM_PARAMETER_PREFIX=/ticketing
   AWS_PROFILE=ticketing-dev     # omit if you use the default profile
   ```
   `terraform output -raw backend_env` prints the first two lines.
4. **Start the backend** and test a file upload:
   ```bash
   cd be && make run
   ```

Without Parameter Store, put the values straight in `.env` and leave
`SSM_PARAMETER_PREFIX` out. `terraform output -raw backend_env_direct` prints
them. You still need credentials (steps 1 and `AWS_PROFILE`) for S3.

The backend caches the settings after the first request. Restart it after
changing a parameter or `.env`.

## Moving to EC2

1. **Make sure no static key is stored.** On EC2 the role provides
   credentials. `create_app_access_key` is `false` by default, so there is
   nothing to do. If you applied it as `true` earlier, set it back in
   `terraform.tfvars`:
   ```
   create_app_access_key = false
   ```
   then `terraform apply`. This deletes the IAM user, its key and the two key
   parameters.
2. **Create an IAM role for the instance** that carries the backend policy
   (`terraform output app_policy_arn`). Console: **IAM → Roles → Create role →
   AWS service → EC2**, attach the policy, name it `ticketing-dev-backend`. The
   console also creates the instance profile. Or with the CLI:
   ```bash
   aws iam create-role --role-name ticketing-dev-backend \
     --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
   aws iam attach-role-policy --role-name ticketing-dev-backend \
     --policy-arn "$(terraform output -raw app_policy_arn)"
   aws iam create-instance-profile --instance-profile-name ticketing-dev-backend
   aws iam add-role-to-instance-profile \
     --instance-profile-name ticketing-dev-backend --role-name ticketing-dev-backend
   ```
3. **Launch the instance in the same region** as the bucket (`us-east-1`) and
   attach the role: under **Advanced details → IAM instance profile** when
   launching, or later **Actions → Security → Modify IAM role**. Require
   IMDSv2. Open port 22 to your IP only, and 80/443 (or a test port such as
   8000) as needed.
4. **Install and configure the backend** (Ubuntu 24.04 shown; Python 3.12+ is
   required):
   ```bash
   sudo apt update && sudo apt install -y python3-venv git
   git clone <repo-url> && cd ticketing-system/be
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   cp .env.example .env && chmod 600 .env
   ```
   Edit `.env`: set `DATABASE_URL`, a new `JWT_SECRET`, and
   ```
   AWS_REGION=us-east-1
   SSM_PARAMETER_PREFIX=/ticketing
   ```
   Do **not** set `AWS_PROFILE` or any AWS keys. For anything beyond a demo,
   use PostgreSQL (for example RDS) rather than a SQLite file on the instance.
5. **Check the instance sees the role:**
   ```bash
   .venv/bin/python -c "import boto3; print(boto3.client('sts').get_caller_identity()['Arn'])"
   ```
   The ARN should contain `assumed-role/ticketing-dev-backend`.
6. **Run it under systemd**, not `run.py` (which reloads on file changes and is
   for development). Create `/etc/systemd/system/ticketing.service`:
   ```ini
   [Unit]
   Description=Ticketing backend
   After=network.target

   [Service]
   User=ubuntu
   WorkingDirectory=/home/ubuntu/ticketing-system/be
   ExecStart=/home/ubuntu/ticketing-system/be/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
   Restart=on-failure

   [Install]
   WantedBy=multi-user.target
   ```
   ```bash
   sudo systemctl daemon-reload && sudo systemctl enable --now ticketing
   journalctl -u ticketing -f
   ```
   Put nginx (or a load balancer) with HTTPS in front of port 8000.
7. **Test:** `curl http://127.0.0.1:8000/api/healthz`, then log in, upload a
   file and request a download URL.
8. **After changing parameters or `.env`:** `sudo systemctl restart ticketing`.

If the backend runs in Docker on the instance, raise the metadata hop limit to
2 (`aws ec2 modify-instance-metadata-options --instance-id <id>
--http-put-response-hop-limit 2`) so the container can reach the role.

## What the Terraform manages

| Resource | Details |
| -------- | ------- |
| S3 bucket | `<project>-<environment>-attachments-<account id>`, private, encrypted, HTTPS-only, ACLs off, versioning on (old versions expire after 30 days), unfinished uploads cleaned after 7 days |
| Log bucket | `<attachments bucket>-logs`, receives S3 access logs for 90 days |
| Parameter Store | `<prefix>/S3_BUCKET`, `S3_REGION`, `S3_PRESIGN_EXPIRE_MINUTES`, `S3_URL` (all SecureString) |
| IAM policy | `s3:PutObject` and `s3:GetObject` on the bucket, `ssm:GetParameters` on `<prefix>/*` |
| IAM user and key (optional) | `create_app_access_key`, default `false`. When `true`, the key id and secret are stored as `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY` (SecureString) |

Outputs:

| Output | Use |
| ------ | --- |
| `backend_env` | the two `.env` lines for the Parameter Store setup |
| `backend_env_direct` | `.env` values that skip Parameter Store |
| `ssm_parameter_prefix` | value for `SSM_PARAMETER_PREFIX` |
| `app_policy_arn` | policy to attach to the instance role |
| `s3_url`, `bucket_name`, `bucket_arn` | bucket details |
| `app_iam_user_name` | the IAM user, when the key is created |
| `ssm_parameter_names` | everything stored in Parameter Store |

Changes worth knowing:

- Defaults to `us-east-1`. Use a region that is enabled in your account: calls
  to a disabled region (for example `af-south-1`) fail with "security token
  included in the request is invalid".
- The IAM policy covers the whole `<prefix>/*` path, so it also applies to the
  key parameters.
- `create_app_access_key` stores the secret key in Terraform state and in a
  SecureString parameter. See the tradeoffs in [README.md](README.md#access-key-tradeoffs).

## Troubleshooting

| Symptom | Cause and fix |
| ------- | ------------- |
| `503 ... Missing in Parameter Store or environment: S3_BUCKET, S3_REGION` | The backend could not read Parameter Store. Check `SSM_PARAMETER_PREFIX`, `AWS_REGION`, credentials, and the server log line `Parameter Store request failed`. |
| `UnrecognizedClientException: security token ... invalid` | Wrong or disabled region, or bad/expired keys. Check `AWS_REGION` and `aws sts get-caller-identity`. |
| `NoCredentialsError` / `Unable to locate credentials` | No profile or role found. Set `AWS_PROFILE` locally, or attach the instance profile on EC2. |
| `AccessDeniedException` on `ssm:GetParameters` | The policy is not attached to the identity, or the prefix does not match. |
| `AccessDenied` on upload or download | The identity lacks `s3:PutObject` / `s3:GetObject` on the bucket. |
| EC2 backend uses a user instead of the role | The key parameters still exist. Set `create_app_access_key = false` and apply. |
| Old settings still used after a change | Settings are cached in memory. Restart the backend. |
