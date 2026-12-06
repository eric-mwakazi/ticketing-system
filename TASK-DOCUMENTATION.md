# DevOps Take-Home: Documentation

**Total time spent:** 16 hours (11 backend, 5 frontend)  
**Repository:** https://github.com/eric-mwakazi/ticketing-system

## Task 1: Version Control Integration
**Time spent:** 16 hours (11 backend, 5 frontend)  
### What I built

A ticketing system where users submit tickets with attachments, admins assign tickets to team members, manage users and roles, and track ticket status and comments.

**Stack:**
- Backend: FastAPI, Python 3.12, SQLAlchemy.
- Frontend: React.
- Database: SQLite locally, PostgreSQL supported.
- Infrastructure: Terraform, AWS S3, SSM Parameter Store.
- Deployment: Docker Compose.

### Storage and secrets

File storage supports two modes through `USE_AWS_S3_AND_SSMs`:
- **Enabled:** Attachments stored in S3, configuration retrieved from SSM, files accessed through presigned URLs.
- **Disabled:** Attachments stored locally and served from `/files/`, without AWS dependencies.

Local secrets use `.env`; cloud secrets use SSM Parameter Store and an EC2 IAM role. `.env`, Terraform state and variable files are excluded from Git.

### Repository and workflow

- GitHub repository initialized and connected over SSH.
- Default branch: `release`.
- Feature branches merged through numbered pull requests.
- Conventional commit messages (`feat(be):`, `feat(fe):`, `ci:`, `chore:`).
- Branch protection: `main` requires 3 approvals; `release` requires 1. Repository administrators have a bypass.
- Separate `.gitignore` files exclude secrets, virtual environments, caches, uploads and Terraform artifacts.
- GitHub Actions run backend/frontend linting, type checks and tests before building and pushing Docker images to Docker Hub.

**Code quality:**
- Backend: Ruff formatting/linting and strict mypy.
- Frontend: ESLint.

### AI usage and engineering decisions

I used Kiro to generate most application code, including backend endpoints, models, frontend components and workflow YAML.

I made the architectural decisions, including:
- FastAPI for its automatic Swagger API documentation.
- JWT authentication through a custom `skey` header.
- JSON request bodies for application data.
- A configurable local/S3 storage strategy.
- In-app notifications instead of email.
- Admin-managed password resets instead of self-service email resets.

Notifications are written in the same database transaction as ticket changes. The frontend polls for updates while the browser tab is visible.

Password resets invalidate existing sessions using `token_version`. Self-service resets and forced password changes remain future improvements.

I reviewed and tested generated code and ran quality checks before merging.

### Challenges

- **Storage portability:** Supporting local disk and S3 storage without maintaining separate application implementations.
- **Dependency management:** Keeping `pyproject.toml` and `requirements.txt` consistent across Docker and Vercel deployments proved challenging.

## Task 2: Containerization with Docker

### What I built
Two images, one per service, tagged under `mwakazi/ticketing-system`.

- **Backend** (`be/Dockerfile`): `python:3.12-slim`, dependencies from
  `requirements.txt`, runs `uvicorn` on port 8000 as a non-root user
  (`appuser`, UID 10001). It has a healthcheck on `/api/healthz`.
  Local uploads go to `/data/uploads`.
- **Frontend** (`fe/Dockerfile`): multi-stage. Node 22 builds the app,
  then nginx serves the static files and forwards `/api` to the backend
  (`BACKEND_URL`, default `http://backend:8000`).
- **Compose** (`deployment-manifests/docker-compose.yaml`): runs both on
  one bridge network. The backend is on port 8000, the frontend on host
  port 3000 (container port 80). The frontend `depends_on` the backend,
  so the backend starts first. The backend reads its settings from
  `be/.env`.

### Build commands
Backend:

```bash
docker build -t mwakazi/ticketing-system:be-release --no-cache .
```

Frontend, with build arguments:

```bash
docker build \
  -t mwakazi/ticketing-system:fe-release \
  --build-arg VITE_PROXY_TARGET=http://backend:8000 \
  --build-arg VITE_PORT=3000 \
  --no-cache .
```

`--no-cache` forces a clean build so no stale layer is reused.

### Challenges
- **Write permission on the uploads mount:** the backend runs as UID
  10001, not root, so it could not write to the bind-mounted
  `be/uploads` folder, which the host user owned. I fixed it by
  creating the folder and giving UID 10001 ownership:

  ```bash
  sudo mkdir -p ../be/uploads
  sudo chown -R 10001:10001 ../be/uploads
  sudo chmod -R 755 ../be/uploads
  ```

  I kept the non-root user and fixed the mount instead of running as
  root. `755` gives the owner write access and everyone else read-only.
- **Frontend depends on backend:** the frontend proxies `/api` to the
  backend by service name over the compose network, so it needs the
  backend running.

### Time spent
About 1 hour to set up and test the containers.

### How AI was used
AI helped with the Dockerfile, which I could not get to build because
of tab and indentation problems. It also helped me work out which
permissions the uploads mount needed so the non-root backend could
write to it.

## Task 3: Cloud Infrastructure

### What I built

Provisioned an Ubuntu 24.04 EC2 instance on AWS using Terraform.

- Static public IP using Elastic IP.
- SSH access through an existing EC2 key pair.
- Security group restricting SSH to my IP and allowing HTTP.
- User data script to install and configure Nginx.
- UFW firewall configured to allow SSH and HTTP.

### Infrastructure deployment

Used Terraform to provision and manage the EC2 instance,
security group and Elastic IP. Cloud-init/user data
automatically configured the web server during startup.

### Verification

- Verified SSH connectivity.
- Confirmed Nginx was running.
- Accessed the customized landing page through the public IP.
- Verified security group and UFW firewall rules.

## Task 4: Cloud storage and networking

### What I built
I created the S3 storage with Terraform (`Infra/Provision/s3.tf`,
`iam.tf`, `ssm.tf`) and applied it to AWS.

- **Attachments bucket:** private. All four public access settings are
  blocked, ACLs are disabled (`BucketOwnerEnforced`), and objects are
  encrypted at rest with SSE-S3 (no KMS cost).
- **HTTPS only:** a bucket policy denies any request that does not use
  TLS (`aws:SecureTransport`).
- **Versioning:** on, so an accidental delete or overwrite can be
  undone. A lifecycle rule expires old versions and cleans up unfinished
  multipart uploads so storage does not grow forever.
- **Access logs:** delivered to a second private, encrypted bucket
  (`<bucket>-logs`) and kept for a limited time.
- **Access control for the app:** an IAM policy gives the backend only
  `s3:PutObject` and `s3:GetObject` on the bucket, and
  `ssm:GetParameters` on its own parameter path. Files are read through
  short-lived presigned URLs, never through a public link.
- **Settings:** the bucket name and region are stored in SSM Parameter
  Store as SecureString, and the backend reads them at startup.

### Upload and retrieval with the AWS CLI
I used the AWS CLI to upload a file to the bucket, retrieve it, and
delete it. After that I removed everything with `terraform destroy`, so
no resources keep running or billing.

TODO: paste the exact commands and their output. For example:
`aws s3 cp <file> s3://<bucket>/`, `aws s3 ls s3://<bucket>/`,
`aws s3 cp s3://<bucket>/<file> .`, `aws s3 rm s3://<bucket>/<file>`.

### Challenges
Getting the backend to talk to S3 without putting access keys in the
code or in `.env`. The backend uses the standard AWS credential chain,
so I logged in with `aws login`, which uses my browser session and
issues short-lived credentials. I exported them into the terminal that
ran the backend server. The backend authenticated to AWS with that session, and no keys were stored in the
repo or in config files. On a server the same chain picks up the
instance's IAM role.

### Time spent
4 hours for all of Task 4, including getting the backend authenticated.

### How AI was used
AI helped make sure the S3 buckets had the correct policies applied. I
also used it to audit the Terraform code against best practices so the
storage ended up secure.
TODO: name one thing the audit changed or caught. The `checkov:skip`
comments in `s3.tf` show you ran a scanner, so say which findings you
accepted and why (for example SSE-S3 instead of KMS to avoid cost).