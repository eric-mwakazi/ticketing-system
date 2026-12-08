# DevOps Take-Home: Documentation

**Total time spent:** 36 hours
**Repository:** https://github.com/eric-mwakazi/ticketing-system

**N/B**: 
<br>
**Please note that the infrastructure instance is currently decommissioned due to cost-optimization but can be built within few minutes upon request as its entirely reproducible with Infrastructure as Code (Terraform & Ansible).**

## Task 1: Version Control Integration
**Time spent:** 16 hours (11 hours backend, 5 hours frontend). This covers building the sample application and wiring it into the Git workflow, not just Git operations.

### What I built

Developed a ticketing system where users can submit tickets with attachments, assign tickets to team/members, track ticket status and comments, and admins can manage users and roles.

**Stack:**
- Backend: FastAPI, Python 3.12, SQLAlchemy.
- Frontend: React.
- Database: relational SQLAlchemy models, SQLite locally and PostgreSQL via `DATABASE_URL`.
- Infrastructure: Terraform, AWS S3, SSM Parameter Store.
- Deployment: Docker Compose.

### Repository and workflow

- Initialized the repo locally and pushed it to GitHub over SSH: `git@github.com:eric-mwakazi/ticketing-system.git`.
- `release` is the default branch; `main` is production. Feature work is merged through numbered pull requests, so the history keeps both the PR number and the branch context.
- Protected both branches: 3 approvals for `main`, 1 for `release`, with an administrator bypass.
- Commits follow a light Conventional Commits style (`feat(be): ...`, `test(be): ...`, `feat(infra): ...`), with separate bot commits for image-tag updates.
- Added per-area `.gitignore` rules so secrets, virtualenvs, caches, uploads and Terraform artifacts never enter Git; only `*.example` files are committed.

### Storage and secrets

Implemented configurable local and AWS S3 storage. When enabled, attachments are stored in S3, configuration is retrieved from SSM Parameter Store, and files are accessed through presigned URLs. When disabled, files are stored locally and served from `/files/`.

Local development uses `.env` files, while cloud deployments use SSM Parameter Store and an EC2 IAM role.

### Challenges

- **Storage portability:** Supporting local disk and S3 storage without maintaining separate application implementations.
- **Dependency management:** Keeping `pyproject.toml` and `requirements.txt` consistent across Docker and Vercel deployments proved challenging.

### How AI was used

I used Kiro(Model choice on *Auto*) to generate most of the application code, including backend endpoints and frontend components.

The architectural decisions came from me, including the technology stack, authentication approach, storage strategy, notification handling and password reset design. I reviewed, tested and refined the generated code, and ran quality checks before merging changes.

AI accelerated implementation, but I remained responsible for reviewing the output and validating that the application worked as expected.

### Code quality

- Backend: Ruff formatting and linting, strict mypy checks.
- Frontend: ESLint.

## Task 2: Containerization with Docker
**Total time spent:** 2 hours
### What I built
Since the project had backend and frontend separated into different directories, I created separate Docker images for each service and used Docker Compose to orchestrate them.

- **Backend:** Python 3.12 slim image, runs FastAPI with Uvicorn as a non-root user (UID 10001), with a health check on `/api/healthz`.
- **Frontend:** Multi-stage build using Node 22 and Nginx to serve the static application and proxy `/api` requests to the backend.
- **Docker Compose:** Runs both services on a shared bridge network, exposing the frontend on port 3000 and the backend on port 8000. Added depends_on to ensure the backend starts before the frontend.

### Build and deployment
- Built separate frontend and backend images tagged under `mwakazi/ticketing-system`, then utitlised Docker Compose to start and connect both services.

- Used `--no-cache` during builds to ensure a clean build without reusing cached layers.
- Frontend was set to proxy API requests to the backend using its Compose service name over the shared network.

### Challenges
The backend runs as a non-root user (UID 10001), so it initially could not write to the host-mounted uploads directory. I resolved this by creating the directory and assigning ownership to UID 10001, allowing uploads while keeping the container running as a non-root user.

### How AI was used

I used AI to help review the Dockerfiles and Docker Compose configuration and troubleshoot container issues app crashiing when I uplaod media through the backend. It helped me identify the uploads directory permission problem and understand how to resolve it without running the backend as root. I reviewed and tested the suggested changes.

## Task 3: Cloud Infrastructure and Task 5: Infrastructure as code (IaC)
**Total time spent:** 4 hours
Task 3 is about provisioning cloud infrastructure and Task 5 focuses on managing it using Infrastructure as Code (IaC) with Terraform. I combined these tasks by using Terraform to provision and manage the necessary AWS resources for the project.

### What I built
Provisioned an Ubuntu 24.04 EC2 instance on AWS using Terraform.
- Static public IP using Elastic IP.
- SSH access through an existing EC2 key pair.
- Security group restricting SSH to my IP and allowing HTTP.
- User data script to install and configure Nginx.
- UFW firewall configured to allow SSH and HTTP.

### Infrastructure deployment
I used Terraform to provision and manage the EC2 instance,
security group and Elastic IP. Cloud-init/user data
automatically configured the web server during startup.

### Verification
- Verified SSH connectivity.
- Confirmed Nginx was running.
- Accessed the customized landing page through the public IP.
- Verified security group and UFW firewall rules.
### Challenge: Public IP connectivity
During EC2 provisioning, I could not log in to the instance using the public IP Terraform provided. I used AI to investigate the issue, which highlighted that the assigned IP address was unusual and not globally routable. The issue was caused by relying on automatic public IP assignment. I resolved it by allocating an Elastic IP and updating Terraform to manage it explicitly using the `aws_eip` resource and `aws_eip_association` as per the task requirments, I had overlooked that point. After applying the changes, I received a new static public IP and successfully logged in to the instance.

## Task 4: Cloud Storage and Networking
**Total time spent:** 3 hours
This task was also built with IaC using Terraform.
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
Used the AWS CLI commands as below:
- To upload: (aws s3 cp test-data/upload/sample.txt \
s3://ticketing-dev-attachments-767397967938/attachments/sample.txt \
--region us-east-1)
- To list: (aws s3 ls s3://ticketing-dev-attachments-767397967938/attachments/ \
--region us-east-1)
- To retrieve: (aws s3 cp s3://ticketing-dev-attachments-767397967938/attachments/sample.txt test-data/download/downloaded-sample.txt --region us-east-1)

I also verified that the backend could access S3 using short-lived AWS credentials without storing permanent access keys in the repository.
### Challenges
Ensuring the S3 configuration followed security best practices. I used AI to audit my Terraform configuration and identify security settings I might have missed. This helped me review bucket permissions, public access restrictions, encryption, versioning, HTTPS enforcement and IAM least-privilege policies. To test backend access, I used short-lived credentials obtained through `aws login`. However in ec2 instance, I configured the instance role to provide the necessary permissions for S3 access, avoiding the need for permanent credentials.

## Task 6: CI/CD Pipeline
**Total time spent:** 3hrs
### What I built
Implemented GitHub Actions workflows to test, build and deploy the ticketing system to the AWS EC2 instance from Task 3.
- Backend and frontend workflows run quality checks and tests.
- Automated checks before image builds and pushes.
- Docker images are built and pushed to Docker Hub with commit SHA tags.
- A manifest workflow updates the correct deployment Compose file.
- AWS Systems Manager (SSM) deploys the updated images to EC2 without SSH access or permanent AWS credentials.
### Deployment workflow
- `main` deploys to production (`prod`).
- `release` deploys to UAT (`uat`).
- Image tags use the service, environment and commit SHA.
- Previous and latest image versions are recorded per environment: [UAT tracker](deployment-manifests/uat/prod_images_trucker.yaml) and [production tracker](deployment-manifests/prod/prod_images_trucker.yaml), for easy rollback.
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

Terraform manages the AWS deployment roles and permissions in [Infra/Provision/ssm-deploy.tf](Infra/Provision/ssm-deploy.tf) .
<br>
Ansible configures the server, Docker, Nginx and monitoring services for initial setup then github actions handles deployments for new code.

### Verification

- Verified that a merge to `release` triggered the build, image push and rollout to the ec2 running the services.
- Confirmed the manifest workflow updated the UAT Compose file and committed the new image tag.
- The `main`/production path is configured but has not been deployed yet; all end-to-end runs so far used `release`/UAT.

### Challenges
- **OIDC authentication:** AWS authentication failed because the Terraform trust policy had an incorrect sub claim. Fixed by inspecting the GitHub OIDC token and updating the trust policy to match the exact immutable-ID subject format.

- **Service detection:** The workflow could not distinguish between services because both used the same Docker Hub repository. Fixed by explicitly passing the service name to the workflow.

### How AI was used

I used Kiro **(Model selection set auto Auto)** to generate and extend the GitHub Actions workflows and Terraform configuration for AWS OIDC, IAM permissions and SSM deployment.
<br>
AI helped identify and resolve the GitHub token permission and OIDC trust policy problems.

## Task 7: Monitoring and Incident Response
**Total time spent:** 7 hours
### What I built
I added monitoring, alerting and an incident response process for the app on the EC2 VM. All of it is
deployed by Ansible [Infra/Configuration](Infra/Configuration), so a rebuilt VM gets the same setup.

| Component | Role |
|---|---|
| Prometheus | Collects and stores metrics (15 days), evaluates alert rules. |
| node-exporter | VM CPU, memory, disk and load. |
| nginx-exporter | HTTP request count and connections from nginx `stub_status`. |
| Alertmanager | Groups, deduplicates and sends alerts by email via SMTP. |
| Grafana | Dashboards and alert view. Datasources: Prometheus, Alertmanager, Loki. |
| Loki and Alloy | Container logs collected by Alloy, aggregated by Loki and searched from Grafana. |

**Risk:** Crucial highlight here is that app logs stored on disk, which is not durable and may be lost if the VM fails, normally they should be stored externally (e.g., S3 or a centralized logging service).

Ansible role [deploy-prometheus](Infra/Configuration/roles/deploy-prometheus) runs the metrics containers on the shared `monitoring` Docker network.
<br>
Prometheus and Alertmanager listen on `127.0.0.1` only, and Grafana is served at `/grafana/` through nginx.
<br>
The `VM overview` dashboard is provisioned from code:
<br>
- CPU
- memory
- disk gauges
- requests per second
- disk I/O, nginx connections and load.

### Alerts

Rules are in [Infra/Configuration/roles/deploy-prometheus/templates/alert-rules.yml.j2](Infra/Configuration/roles/deploy-prometheus/templates/alert-rules.yml.j2) .

Thresholds are Ansible variables.

| Alert | Condition | Severity |
|---|---|---|
| HighCpuUsage / CriticalCpuUsage | CPU above 85% / 95% for 5 min | warning / critical |
| HighMemoryUsage / CriticalMemoryUsage | Memory above 85% for 5 min / 95% for 2 min | warning / critical |
| HighDiskUsage / CriticalDiskUsage | Root disk above 80% for 10 min / 90% for 5 min | warning / critical |
| DiskWillFillIn24h | Linear prediction from the last 6 hours says the disk fills within 24 hours | warning |
| MonitoringTargetDown | Any scrape target (node-exporter or nginx-exporter) down for 2 min | critical |
| HighRequestRate | Above 50 requests per second for 5 min | warning |

**Delivery:**
- Alertmanager and Grafana send alerts by email using the SMTP settings configured by `deploy-alert-email`.
- Recipients are set with `ALERT_EMAIL_TO` in `Infra/Configuration/vars/secrets.yml`.
- Alerts also appear in Grafana and Prometheus if email delivery fails.

### Incident response

Please find the [Incident Response runbook here](docs/incident-response.md).

This covers severity levels, roles, an eight-step procedure (detect, acknowledge, assess, communicate, mitigate, investigate, resolve, review), a playbook for every alert, rollback using the recorded previous image tag, what to do when alerts stop arriving.
### Verification
Done:
- In Prometheus (`127.0.0.1:9090/targets`), check that `node`, `nginx` and `prometheus` confirmed its status as up.
- In Grafana I open `VM overview` and confirm the panels show data.
- Triggered alerts, used the stress-ng tool for CPU, and confirmed the alert appears in Grafana and arrives by email, then later shows as resolved.
- Stopped the exporter container (`cd /opt/ticketing-system/prometheus && sudo docker compose stop nginx-exporter`) and confirmed `MonitoringTargetDown` fires for the `nginx` job; restarted it and confirmed the alert resolves. Stopping host nginx alone does not trigger this rule, because Prometheus scrapes the exporter, not nginx itself.

### Limitations
- Nothing probes the app from outside. A broken backend behind a healthy nginx would not trigger an alert. A blackbox probe of `/api/healthz` is the next step.
- There is no `NginxDown` rule: `MonitoringTargetDown` only covers the exporters. If host nginx itself stops, the app is unreachable but no alert fires.
- Prometheus cannot alert on its own downtime, because no rules are evaluated while it is down. An external uptime check or dead-man's-switch is needed for that.
- Next step: implement external uptime checks and additional notification channels to cover VM downtime scenarios with Uptime Kuma.
### How AI was used
AI came into play for generating the:
- Building the alerting rules.
- Designing the Grafana dashboards.
- Tweaking stress-ng commands for testing alerts.
- Drafted for me set of commands to ingest synthetic alerts into Alertmanager, which helped test the email delivery path without triggering real alerts. Find the documentation in [docs/alert-email-testing.md](docs/alert-email-testing.md).

---

## Task 7: Linux Virtualization and Hypervisors
**Total time spent:** 1 hour
### What I built
This task was done in my already existig homelab running **Proxmox VE** that uses **KVM/QEMU** for full virtualization.

I reused the Terraform VM code from an earlier Proxmox homelab setup and adapted it for this task. The deployment has two parts:

- **Base template:** `Infra/TASK7/cloudinitVM.sh` runs locally on the Proxmox host. It uses the `qm` CLI to create **`baseVm`** (VMID `8000`) from an Ubuntu 22.04 cloud image, configures cloud-init, installs the QEMU guest agent and basic tools, then converts the VM into a Proxmox template with `qm template`.
- **VM deployment:** `Infra/TASK7` contains the Terraform configuration that clones `baseVm` and creates **`devops-vm`** with:
  - Ubuntu cloud-init Linux.
  - 1 vCPU, 1 GB RAM, 20 GB disk.
  - Static IP `192.168.1.83/24`, gateway `192.168.1.1`, DNS `8.8.8.8` / `1.1.1.1`.
  - SSH user `eric` with my public keys.
  - Proxmox guest agent, `onboot` and a serial console.

The usage steps and prerequisites are in [Infra/TASK7/README.md](Infra/TASK7/README.md).

### Verification

- `terraform fmt -check` and `terraform validate` pass.
- `terraform state list` tracks only `proxmox_vm_qemu.devops-vm-node-01[0]`.
- On the Proxmox host, `qm list` shows `devops-vm` after `terraform apply`.
- Confirmed SSH with `ssh eric@192.168.1.83`, then checked `hostnamectl` and `ip -4 addr`.

### Challenges

- **Provider/schema mismatch:** The old code pinned `v3.0.1-rc2`, which Terraform rejects because of the `v` prefix, and its resource schema did not match the HCL. I moved to `3.0.2-rc04`, used the newer `cpu` block instead of the deprecated top-level `cpu_type`/`cores`/`sockets` settings, and ran `terraform init -upgrade` after the version change so Terraform downloaded the matching provider schema.

### How AI was used

I used AI to review the reused Terraform code and the template script. It helped me identify the provider/schema mismatch. I reviewed the changes, ran `terraform validate`, `terraform fmt -check` and `bash -n`, and checked the state before keeping the result.
