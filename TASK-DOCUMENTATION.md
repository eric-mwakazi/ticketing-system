# DevOps Take-Home: Documentation

**Total time spent:** 16 hours (11 backend, 5 frontend)  
**Repository:** https://github.com/eric-mwakazi/ticketing-system

## Task 1: Version Control Integration

### What I built

Developed a ticketing system where users can submit tickets with attachments, admins assign tickets to team members, manage users and roles, and track ticket status and comments.

**Stack:**
- Backend: FastAPI, Python 3.12, SQLAlchemy.
- Frontend: React.
- Database: SQLite locally, with PostgreSQL support.
- Infrastructure: Terraform, AWS S3, SSM Parameter Store.
- Deployment: Docker Compose.

### Repository and workflow

- Initialized and connected the GitHub repository over SSH.
- Used `release` as the default branch.
- Managed development through feature branches and numbered pull requests.
- Followed Conventional Commits.
- Configured branch protection: 3 approvals for `main` and 1 for `release`, with an administrator bypass.
- Added `.gitignore` rules to exclude secrets, virtual environments, caches, uploads and Terraform artifacts.
- Configured GitHub Actions to run linting, type checks and tests before building and pushing Docker images to Docker Hub.

### Storage and secrets

Implemented configurable local and AWS S3 storage. When enabled, attachments are stored in S3, configuration is retrieved from SSM Parameter Store, and files are accessed through presigned URLs. When disabled, files are stored locally and served from `/files/`.

Local development uses `.env` files, while cloud deployments use SSM Parameter Store and an EC2 IAM role.

### Challenges

- **Storage portability:** Supporting local disk and S3 storage without maintaining separate application implementations.
- **Dependency management:** Keeping `pyproject.toml` and `requirements.txt` consistent across Docker and Vercel deployments proved challenging.

### How AI was used

I used Kiro to generate most of the application code, including backend endpoints, database models, frontend components and GitHub Actions workflow YAML.

I made the main architectural decisions, including the technology stack, authentication approach, storage strategy, notification handling and password reset design. I reviewed, tested and refined the generated code, and ran quality checks before merging changes.

AI accelerated implementation, but I remained responsible for reviewing the output and validating that the application worked as expected.

### Code quality

- Backend: Ruff formatting and linting, strict mypy checks.
- Frontend: ESLint.
- GitHub Actions: Automated checks before image builds and pushes.

### Time spent

About 16 hours (11 hours backend, 5 hours frontend).

## Task 2: Containerization with Docker

### What I built

Containerized the ticketing system using separate Docker images for the frontend and backend.

- **Backend:** Python 3.12 slim image, runs FastAPI with Uvicorn as a non-root user (UID 10001), with a health check on `/api/healthz`.
- **Frontend:** Multi-stage build using Node 22 and Nginx to serve the static application and proxy `/api` requests to the backend.
- **Docker Compose:** Runs both services on a shared bridge network, exposing the frontend on port 3000 and the backend on port 8000.

### Build and deployment

Built separate frontend and backend images tagged under `mwakazi/ticketing-system`. Used Docker Compose to start and connect both services.

Used `--no-cache` during builds to ensure a clean build without reusing cached layers.

### Challenges

The backend runs as a non-root user (UID 10001), so it initially could not write to the host-mounted uploads directory. I resolved this by creating the directory and assigning ownership to UID 10001, allowing uploads while keeping the container running as a non-root user.

I also configured the frontend to proxy API requests to the backend using its Compose service name over the shared network.

### How AI was used

I used AI to help review the Dockerfiles and Docker Compose configuration, understand multi-stage builds, and troubleshoot container issues. It helped me identify the uploads directory permission problem and understand how to resolve it without running the backend as root. I reviewed and tested the suggested changes.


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
### Challenge: Public IP connectivity
During EC2 provisioning, I could not log in to the instance using the public IP Terraform provided. I used AI to investigate the issue, which highlighted that the assigned IP address was unusual and not globally routable. The issue was caused by relying on automatic public IP assignment. I resolved it by allocating an Elastic IP and updating Terraform to manage it explicitly using the `aws_eip` resource and `aws_eip_association`. After applying the changes, I received a new public IP and successfully logged in to the instance.

## Task 4: Cloud Storage and Networking
### What I built
Provisioned secure AWS S3 storage using Terraform.
- Private attachments bucket with all public access blocked.
- SSE-S3 encryption and bucket versioning.
- HTTPS-only access enforced through bucket policy.
- Separate private bucket for access logs.
- Lifecycle rules for old object versions and incomplete uploads.
- IAM policies restricting backend access to required S3 and SSM actions.
- SSM Parameter Store for securely storing bucket configuration.

### Storage operations

Used the AWS CLI to upload, list, retrieve and delete files. Verified that the backend could access S3 using short-lived AWS credentials without storing permanent access keys in the repository.

### Challenges

Ensuring the S3 configuration followed security best practices. I used AI to audit my Terraform configuration and identify security settings I might have missed. This helped me review bucket permissions, public access restrictions, encryption, versioning, HTTPS enforcement and IAM least-privilege policies. I also configured backend authentication through the standard AWS credential chain using short-lived credentials obtained through `aws login`.
## Task 5: CI/CD Pipeline

### What I built

Implemented GitHub Actions workflows to test, build and deploy the ticketing system to the AWS EC2 instance from Task 3.

- Backend and frontend workflows run quality checks and tests.
- Docker images are built and pushed to Docker Hub with commit SHA tags.
- A manifest workflow updates the correct deployment Compose file.
- AWS Systems Manager (SSM) deploys the updated images to EC2 without SSH access or permanent AWS credentials.

### Deployment workflow

- `main` deploys to production (`prod`).
- `release` deploys to UAT (`uat`).
- Image tags use the service, environment and commit SHA.
- Previous and latest image versions are recorded in `prod_images_trucker.yaml` for rollback.
- The deployment workflow verifies the source branch matches the target environment before updating the manifest.

### Cloud integration

| AWS service | Purpose |
|---|---|
| IAM OIDC | Allows GitHub Actions to assume an AWS role using short-lived credentials. |
| Systems Manager | Executes deployment commands on EC2 without SSH. |
| EC2 IAM role | Allows the instance to receive SSM commands. |
| SSM Parameter Store | Stores application configuration. |
| S3 | Stores ticket attachments. |
| EC2 and Elastic IP | Hosts the deployed application. |

Terraform manages the AWS deployment roles and permissions in `Infra/Provision/ssm-deploy.tf`. Ansible configures the server, Docker, Nginx and monitoring services.

### Verification

- Verified that a merge to `release` triggered the build and image push.
- Confirmed the manifest workflow updated the UAT Compose file and committed the new image tag.
- Checked the AWS IAM role and its trust policy using the AWS CLI.

### Challenges

- **Dispatch permissions:** Fixed a GitHub token permission issue by granting repository Contents read and write access.
- **Branch handling:** Corrected the workflow to use the branch provided by the dispatch instead of assuming `master`.
- **Branch protection:** Configured the workflow to use a token owner with permission to bypass the branch protection rule.
- **OIDC authentication:** Fixed the `sub` claim in the Terraform trust policy. A temporary workflow step that printed the token claims showed the repository uses GitHub's immutable-ID subject format (`repo:<owner>@<owner_id>/<repo>@<repo_id>:ref:refs/heads/release`), so the trust policy now matches that exact value.
- **Service detection:** Explicitly passed the service name because both images use the same Docker Hub repository.

### How AI was used

I used Kiro to generate and extend the GitHub Actions workflows and Terraform configuration for AWS OIDC, IAM permissions and SSM deployment.

I chose the deployment architecture, reviewed the generated configuration, ran the workflows and used the resulting error logs to troubleshoot issues. AI helped identify and resolve the GitHub token permission and OIDC trust policy problems.

## Task 6: Monitoring and Incident Response

### What I built

Added monitoring, alerting and an incident response process for the app on the EC2 VM. All of it is
deployed by Ansible (`Infra/Configuration`), so a rebuilt VM gets the same setup.

| Component | Role |
|---|---|
| Prometheus | Collects and stores metrics (15 days), evaluates alert rules. |
| node-exporter | VM CPU, memory, disk and load. |
| nginx-exporter | HTTP request count and connections from nginx `stub_status`. |
| Alertmanager | Groups alerts and sends them to the backend. |
| Grafana | Dashboards and alert view. Datasources: Prometheus, Alertmanager, Loki. |
| Loki and Alloy | Container logs (already in place), searched from Grafana. |

Ansible role `deploy-prometheus` runs the metrics containers on the shared `monitoring` Docker network.
Prometheus and Alertmanager listen on `127.0.0.1` only, and Grafana is served at `/grafana/` through nginx.
The `VM overview` dashboard is provisioned from code: CPU, memory and disk gauges, requests per second, disk
I/O, nginx connections and load.

### Alerts

Rules are in `roles/deploy-prometheus/templates/alert-rules.yml.j2`. Thresholds are Ansible variables.

| Alert | Condition | Severity |
|---|---|---|
| HighCpuUsage / CriticalCpuUsage | CPU above 85% / 95% for 5 min | warning / critical |
| HighMemoryUsage / CriticalMemoryUsage | Memory above 85% for 5 min / 95% for 2 min | warning / critical |
| HighDiskUsage / CriticalDiskUsage | Root disk above 80% for 10 min / 90% for 5 min | warning / critical |
| DiskWillFillIn24h | Linear prediction from the last 6 hours says the disk fills within 24 hours | warning |
| MonitoringTargetDown | Any scrape target (including nginx) down for 2 min | critical |
| HighRequestRate | Above 50 requests per second for 5 min | warning |

Delivery: Alertmanager posts each alert to `POST /api/alerts/webhook` on the backend. The backend stores it and
streams it to admins on the **Alerts** page in the app (Server-Sent Events, with reconnect that does not lose
events). The endpoint is protected by API keys that admins create in the app with a lifetime of a day, week,
month or a custom date. Only a hash of the key is stored, and keys can be revoked. Alerts also appear in Grafana
and Prometheus if delivery fails.

### Incident response

`docs/incident-response.md` is the runbook: severity levels, roles, an eight-step procedure (detect,
acknowledge, assess, communicate, mitigate, investigate, resolve, review), a playbook for every alert,
rollback using the recorded previous image tag, what to do when alerts stop arriving, a blameless post-mortem
template and starting reliability targets.

### Verification

Done:
- `ansible-playbook --syntax-check` passes, and all new templates render to valid YAML.
- Backend: Ruff, mypy and 331 tests pass, including key creation, expiry, revocation, webhook authentication and admin-only access.
- Frontend: format, lint, type check and 56 tests pass.

Still to do on the VM after deploying (not yet run):
- In Prometheus (`127.0.0.1:9090/targets`), check that `node`, `nginx` and `prometheus` are up.
- Open `VM overview` in Grafana and confirm the panels show data.
- Trigger an alert, for example `stress-ng --cpu 0 --timeout 600` for CPU, and confirm it appears on the app's Alerts page and later shows as resolved.
- Stop nginx and confirm `MonitoringTargetDown` fires.

### Limitations

- Requests are totals from nginx, not split by endpoint or status code. The backend has no application metrics (latency, error rate), so there is no alert on errors or slow responses yet.
- Nothing probes the app from outside. A broken backend behind a healthy nginx would not trigger an alert. A blackbox probe of `/api/healthz` is the next step.
- Alerts reach admins through the app only. If the whole VM is down, nothing is delivered, because Prometheus runs on the same VM. An external uptime check or a second notification channel would cover that.
- The availability targets in the runbook are proposals, not measured SLOs.

### Challenges

- **Reaching nginx from a container:** `stub_status` is served by the host nginx, so the exporter reaches it through `host.docker.internal`. The location only allows localhost and Docker network ranges.
- **Host metrics from a container:** node-exporter reads the host through a read-only `/` mount and the host PID namespace, and it excludes Docker's own mounts so the disk figures match the VM.
- **Alert delivery auth:** a shared secret in an env var could not expire or be revoked, so I replaced it with expiring API keys.
- **Streaming through proxies:** the stream sends keepalives and an `X-Accel-Buffering: no` header so nginx does not hold events back.

### How AI was used

I used Kiro to write the Ansible role, alert rules, dashboard, backend endpoints, frontend page and the runbook. I chose
the tools, the alert thresholds, the delivery path (through the app) and the key-expiry requirement, and reviewed
the generated code. The checks listed under "Done" were run; the VM checks are still pending.

### Scheduled VM stop and start

To save cost, Terraform (`Infra/Provision/vm-schedule.tf`) creates EventBridge Scheduler schedules that stop the
VM at 17:00 and start it at 09:00 East Africa Time (`Africa/Nairobi`, no daylight saving). A scoped IAM role lets the
scheduler call only `ec2:StartInstances` and `ec2:StopInstances` on this instance. The Elastic IP and disk persist, and
containers restart on boot. The times and an on/off switch are variables. The scheduler is free at this volume, and
stopping 16 hours a day saves about $5 a month on a t3.micro. While stopped, the app and monitoring are off, which
is an accepted trade-off for a non-production environment.

`terraform plan` first wanted to replace the instance because of existing drift (`associate_public_ip_address`: AWS
`true`, config `false`). I added `ignore_changes` for that attribute, and the plan is now 4 resources to add and none
changed or destroyed.

With `vm_notification_email` set, an EventBridge rule on EC2 state-change events sends an email through SNS when the
VM is stopping and when it is running again, whether the change came from the schedule or by hand.

