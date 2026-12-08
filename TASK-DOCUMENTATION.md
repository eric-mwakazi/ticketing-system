
# DevOps Take-Home: Documentation

**Total time spent:** 36 hours

**Repository:** https://github.com/eric-mwakazi/ticketing-system

> **Status:** The AWS EC2 environment has been decommissioned for cost optimization. The infrastructure is reproducible using Terraform and Ansible and can be redeployed when required.

---

## Table of Contents

1. [Time Breakdown](#time-breakdown)
2. [Architecture Overview](#architecture-overview)
3. [Repository Layout](#repository-layout)
4. [Task 1: Version Control Integration](#task-1-version-control-integration)
5. [Task 2: Containerization with Docker](#task-2-containerization-with-docker)
6. [Task 3: Cloud Infrastructure and Task 5: Infrastructure as Code](#task-3-cloud-infrastructure-and-task-5-infrastructure-as-code-iac)
7. [Task 4: Cloud Storage and Networking](#task-4-cloud-storage-and-networking)
8. [Task 6: CI/CD Pipeline](#task-6-cicd-pipeline)
9. [Task 7: Monitoring and Incident Response](#task-7-monitoring-and-incident-response)
10. [Task 8: Linux Virtualization and Hypervisors](#task-8-linux-virtualization-and-hypervisors)
11. [Security](#security)
12. [Cost Control](#cost-control)
13. [Deliverables and Verification Checklist](#deliverables-and-verification-checklist)
14. [Limitations and Next Steps](#limitations-and-next-steps)

---

## Time Breakdown

| Task | Description | Time spent |
|---|---|---:|
| Task 1 | Version Control Integration | 16 hours |
| Task 2 | Containerization with Docker | 2 hours |
| Tasks 3 and 5 | Cloud Infrastructure and Infrastructure as Code (IaC) | 4 hours |
| Task 4 | Cloud Storage and Networking | 3 hours |
| Task 6 | CI/CD Pipeline | 3 hours |
| Task 7 | Monitoring and Incident Response | 7 hours |
| Task 8 | Linux Virtualization and Hypervisors | 1 hour |
| **Total** | | **36 hours** |

---

## Architecture Overview

The solution uses GitHub Actions for CI/CD, Docker Hub for container image storage, AWS Systems Manager for remote deployment, and EC2 to host the application.

Terraform provisions the AWS infrastructure, while Ansible configures the server and its supporting services.

### Deployment workflow

```mermaid
flowchart TD
    A[Developer] --> B[GitHub Repository]
    B --> C[GitHub Actions]
    C --> D[Run Tests and Quality Checks]
    D --> E[Build Docker Images]
    E --> F[Push Images to Docker Hub]
    F --> G[Update Deployment Manifest]
    G --> H[AWS OIDC Authentication]
    H --> I[SSM Run Command]
    I --> J[EC2 Instance]
    J --> K[Docker Compose Deployment]

    L[Terraform] --> M[AWS Infrastructure]
    M --> J

    N[Ansible] --> O[Server Configuration]
    O --> J
    O --> P[Monitoring Stack]
```

### Infrastructure and supporting services

| Component | Responsibility |
|---|---|
| GitHub | Source control and pull request management |
| GitHub Actions | Automated testing, image builds and deployments |
| Docker Hub | Container image registry |
| Terraform | AWS infrastructure provisioning and IAM configuration |
| AWS OIDC | Short-lived authentication for GitHub Actions |
| AWS SSM | Remote command execution and configuration storage |
| EC2 | Application hosting |
| Ansible | Server configuration, Docker, Nginx and monitoring setup |
| S3 | Private attachment storage |
| Prometheus | Infrastructure metrics and alert evaluation |
| Grafana | Monitoring dashboards |
| Loki and Alloy | Container log collection and aggregation |
| Alertmanager | Alert routing and email notifications |

---

## Repository Layout

The repository is organized around application development, infrastructure provisioning, configuration management, deployment automation and operational documentation.
Full repository layout here: [project-structured.txt](project-structured.txt):
```text
ticketing-system/
│
├── backend/
│   ├── app/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── Dockerfile
│   └── nginx.conf
│
├── deployment-manifests/
│   ├── uat/
│   │   ├── docker-compose.yml
│   │   └── prod_images_trucker.yaml
│   └── prod/
│       └── prod_images_trucker.yaml
│
├── Infra/
│   ├── Provision/
│   │   └── ssm-deploy.tf
│   │
│   ├── Configuration/
│   │   ├── roles/
│   │   │   └── deploy-prometheus/
│   │   └── vars/
│   │
│   └── TASK7/
│       ├── cloudinitVM.sh
│       └── README.md
│
├── docs/
│   ├── incident-response.md
│   └── alert-email-testing.md
│
├── test-data/
│   ├── upload/
│   └── download/
│
├── .github/
│   └── workflows/
│
├── docker-compose.yml
└── TASK-DOCUMENTATION.md
```

*The layout above highlights the main components and evidence paths relevant to the implementation.*

---

## Task 1: Version Control Integration

**Time spent:** 16 hours (11 hours backend, 5 hours frontend). This covers building the sample application and wiring it into the Git workflow, not just Git operations.

### What I built

Developed a ticketing system where users can submit tickets with attachments, assign tickets to teams/members, track ticket status and comments, and admins can manage users and roles.

**Stack:**

- Backend: FastAPI, Python 3.12, SQLAlchemy.
- Frontend: React.
- Database: Relational SQLAlchemy models, SQLite locally and PostgreSQL via `DATABASE_URL`.
- Infrastructure: Terraform, AWS S3, SSM Parameter Store.
- Deployment: Docker Compose.

### Repository and workflow

- Initialized the repository locally and pushed it to GitHub over SSH: `git@github.com:eric-mwakazi/ticketing-system.git`.
- `release` is the default branch; `main` is production. Feature work is merged through numbered pull requests, so the history keeps both the PR number and branch context.
- Protected both branches: 3 approvals for `main`, 1 for `release`, with an administrator bypass.
<img src="assets/images/directmerge-blocked.png" alt="Direct merge blocked">
- Commits follow a light Conventional Commits style (`feat(be): ...`, `test(be): ...`, `feat(infra): ...`), with separate bot commits for image-tag updates.
- Added per-area `.gitignore` rules so secrets, virtual environments, caches, uploads and Terraform artifacts never enter Git; only `*.example` files are committed.
- Designed database ERD to model tickets, users, roles, teams, and attachments.
<img src="assets/db/ticketing-system.png" alt="Database ERD" style="max-width:100%;">
- Find the detailed database ERD diagram here [assets/db/ticketing-system.pdf](assets/db/ticketing-system.pdf).
### Storage and secrets

Implemented configurable local and AWS S3 storage. When enabled, attachments are stored in S3, configuration is retrieved from SSM Parameter Store, and files are accessed through presigned URLs. When disabled, files are stored locally and served from `/files/`.

Local development uses `.env` files, while cloud deployments use SSM Parameter Store and an EC2 IAM role.

### Challenges

- **Storage portability:** Supporting local disk and S3 storage without maintaining separate application implementations.
- **Dependency management:** Keeping `pyproject.toml` and `requirements.txt` consistent across Docker and Vercel deployments proved challenging.

### How AI was used

I used Kiro (model choice set to Auto) to generate most of the application code, including backend endpoints and frontend components.

The architectural decisions came from me, including the technology stack, authentication approach, storage strategy, notification handling and password reset design. I reviewed, tested and refined the generated code, and ran quality checks before merging changes.

AI accelerated implementation, but I remained responsible for reviewing the output and validating that the application worked as expected.

### Code quality

- Backend: Ruff formatting and linting, strict mypy checks.
- Frontend: ESLint.

---

## Task 2: Containerization with Docker

**Time spent:** 2 hours

### What I built

Since the project had backend and frontend separated into different directories, I created separate Docker images for each service and used Docker Compose to orchestrate them.

- **Backend:** Python 3.12 slim image, runs FastAPI with Uvicorn as a non-root user (UID 10001), with a health check on `/api/healthz`.
- **Frontend:** Multi-stage build using Node 22 and Nginx to serve the static application and proxy `/api` requests to the backend.
- **Docker Compose:** Runs both services on a shared bridge network, exposing the frontend on port 3000 and the backend on port 8000. Added `depends_on` to ensure the backend starts before the frontend.
- Backend Dockerfile located at [be/Dockerfile](be/Dockerfile).
- Frontend Dockerfile located at [fe/Dockerfile](fe/Dockerfile).

### Build and deployment

- Built separate frontend and backend images tagged under `mwakazi/ticketing-system`
- Backend build
<img src="assets/images/backendbuild.png" alt="Backend Docker build" style="max-width:100%;">
- Frontend build
<img src="assets/images/frontendbuild.png" alt="Frontend Docker build" style="max-width:100%;">

- Used `--no-cache` during builds to ensure a clean build without reusing cached layers.
- Ran docker images to verify the built images were available locally.
<img src="assets/images/dockerimages.png" alt="Docker images" style="max-width:100%;">

- Then utilized Docker Compose to start and connect both services with `docker-compose up` with [docker-compose.yaml](deployment-manifests/docker-compose.yaml). I dint use detached mode initially as is recommended for debugging.
<img src="assets/images/docker-compose-up.png" alt="Docker Compose up" style="max-width:100%;">

- Frontend was set to proxy API requests to the backend using its Compose service name over the shared network.
- Login Page
<img src="assets/images/login.png" alt="Login Page" style="max-width:100%;">
- Normal User
<img src="assets/images/normal-user.png" alt="Normal User" style="max-width:100%;">
- Admin User
<img src="assets/images/admin-user.png" alt="Admin User" style="max-width:100%;">
- Backend Swagger UI
<img src="assets/images/backend-swagger.png" alt="Backend Swagger UI" style="max-width:100%;">

### Clean Up
- Stop containers with `docker-compose down`.
- Delete the built images:

  <img src="assets/images/docker-rmi.png" alt="Docker Remove Images" style="max-width:100%;">

  <img src="assets/images/docker-rmi1.png" alt="Docker Remove Images" style="max-width:100%;">

### Challenges

The backend runs as a non-root user (UID 10001), so it initially could not write to the host-mounted uploads directory. I resolved this by creating the directory and assigning ownership to UID 10001, allowing uploads while keeping the container running as a non-root user.

### How AI was used

I used AI to help review the Dockerfiles and Docker Compose configuration and troubleshoot container issues, including the application crashing when I uploaded media through the backend.

It helped me identify the uploads directory permission problem and understand how to resolve it without running the backend as root. I reviewed and tested the suggested changes.

---

## Task 3: Cloud Infrastructure and Task 5: Infrastructure as Code (IaC)

**Time spent:** 4 hours

Task 3 is about provisioning cloud infrastructure, while Task 5 focuses on managing it using Infrastructure as Code (IaC) with Terraform. I combined these tasks by using Terraform to provision and manage the necessary AWS resources for the project.

### What I built

Provisioned an Ubuntu 24.04 EC2 instance on AWS using Terraform.

- Static public IP using Elastic IP.
- SSH access through an existing EC2 key pair.
- Security group restricting SSH to my IP and allowing HTTP.
- User data script to install and configure Nginx.
- UFW firewall configured to allow SSH and HTTP.

### Infrastructure deployment

I used Terraform to provision and manage the EC2 instance, security group and Elastic IP.

Inside directory [Infra/Provision](Infra/Provision) I ran 
```bash
terraform init
terraform plan -out ec2
terraform apply ec2
```

Out after provisioning the EC2 instance:
<img src="assets/images/terraform-apply.png" alt="Terraform Apply" style="max-width:100%;">

Cloud-init/user data automatically configured the web server during startup.

### Verification
- Public Ip address of the EC2 instance.
<img src="assets/images/public-ip.png" alt="Public IP" style="max-width:100%;">

- Verified SSH connectivity.
<img src="assets/images/ssh-connectivity.png" alt="SSH Connectivity" style="max-width:100%;">
<img src="assets/images/ssh-connectivity1.png" alt="SSH Connectivity" style="max-width:100%;">
- Confirmed Nginx was running.
<img src="assets/images/nginx-running1.png" alt="Nginx Running" style="max-width:100%;">

- Accessed the customized landing page through the public IP.
<img src="assets/images/nginx-running.png" alt="Nginx Running" style="max-width:100%;">
- Verified security group and UFW firewall rules.
<img src="assets/images/security-group-ufw.png" alt="Security Group and UFW Rules" style="max-width:100%;">


### Challenge: Public IP connectivity

During EC2 provisioning, I could not log in to the instance using the public IP Terraform provided.

I used AI to investigate the issue, which highlighted that the assigned IP address was unusual and not globally routable. The issue was caused by relying on automatic public IP assignment.

I resolved it by allocating an Elastic IP and updating Terraform to manage it explicitly using the `aws_eip` resource and `aws_eip_association`. After applying the changes, I received a new static public IP and successfully logged in to the instance.

---

## Task 4: Cloud Storage and Networking

**Time spent:** 3 hours

This task was also built with IaC using Terraform.

### What I built

Provisioned secure AWS S3 storage using Terraform.

- S3 Buckets
<img src="assets/images/s3-bucket.png" alt="S3 Buckets" style="max-width:100%;">
- VPC
<img src="assets/images/vpc.png" alt="VPC" style="max-width:100%;">
- Private attachments bucket with all public access blocked.
- SSE-S3 encryption and bucket versioning.
- HTTPS-only access enforced through bucket policy.
- Separate private bucket for access logs.
- Lifecycle rules for old object versions and incomplete uploads.
- IAM policies restricting backend access to required S3 and SSM actions.
- SSM Parameter Store for securely storing bucket configuration.

### Storage operations

Used the AWS CLI commands below to verify S3 operations.

**Upload:**

```bash
aws s3 cp test-data/upload/sample.txt \
  s3://ticketing-dev-attachments-767397967938/attachments/sample.txt \
  --region us-east-1
```
<img src="assets/images/s3-upload.png" alt="S3 Upload" style="max-width:100%;">

**List:**

```bash
aws s3 ls \
  s3://ticketing-dev-attachments-767397967938/attachments/ \
  --region us-east-1
```
<img src="assets/images/s3-list.png" alt="S3 List" style="max-width:100%;">

**Retrieve:**

```bash
aws s3 cp \
  s3://ticketing-dev-attachments-767397967938/attachments/sample.txt \
  test-data/download/downloaded-sample.txt \
  --region us-east-1
```
<img src="assets/images/s3-retrieve.png" alt="S3 Retrieve" style="max-width:100%;">

I also verified that the backend could access S3 using short-lived AWS credentials without storing permanent access keys in the repository.

### Challenges

Ensuring the S3 configuration followed security best practices was challenging.

I used AI to audit my Terraform configuration and identify security settings I might have missed. This helped me review bucket permissions, public access restrictions, encryption, versioning, HTTPS enforcement and IAM least-privilege policies.

To test backend access, I used short-lived credentials obtained through `aws login`. In the EC2 instance, I configured the instance role to provide the necessary permissions for S3 access, avoiding the need for permanent credentials.

---

## Task 6: CI/CD Pipeline

**Time spent:** 3 hours

### What I built

Implemented GitHub Actions workflows to test, build and deploy the ticketing system to the AWS EC2 instance from Task 3.

- Backend and frontend workflows run quality checks and tests.
- Automated checks before image builds and pushes.
- Docker images are built and pushed to Docker Hub with commit SHA tags.

- A manifest workflow updates the correct deployment Compose file.

- AWS Systems Manager (SSM) deploys the updated images to EC2 without SSH access or permanent AWS credentials.
<img src="assets/images/github-actions-ssm-deploy.png" alt="GitHub Actions SSM Deploy" style="max-width:100%;">
- Image updated in the EC2 instance via SSM commands.
  Before the deployment, the EC2 instance had the previous image version.
  <img src="assets/images/github-actions-ssm-deploy-before.png" alt="GitHub Actions SSM Deploy Before" style="max-width:100%;">

  After the deployment, the result of the SSM command execution is shown below.
  <img src="assets/images/github-actions-ssm-deploy-result.png" alt="GitHub Actions SSM Deploy Result" style="max-width:100%;">
- [Backend release workflow here](.github/workflows/be-release.yml)
- [Frontend release workflow here](.github/workflows/fe-release.yml)

### Deployment workflow

- `main` deploys to production (`prod`).
- `release` deploys to UAT (`uat`).
- Image tags use the service, environment and commit SHA.
- Previous and latest image versions are recorded per environment to support rollback:
  - [UAT image tracker](deployment-manifests/uat/prod_images_trucker.yaml)
  - [Production image tracker](deployment-manifests/prod/prod_images_trucker.yaml) — file not yet added.
- The deployment workflow verifies the source branch matches the target environment before updating the manifest.
- See attached actions links to actual workflow in action:
  - [Build](https://github.com/eric-mwakazi/ticketing-system/actions/runs/48135166680/job/147721999570).
  - [Deploy](https://github.com/eric-mwakazi/ticketing-system/actions/runs/48135400366).
### Cloud integration

| AWS service | Purpose |
|---|---|
| IAM OIDC | Allows GitHub Actions to assume an AWS role using short-lived credentials. |
| Systems Manager | Executes deployment commands on EC2 without SSH. |
| EC2 IAM role | Allows the instance to receive SSM commands. |
| SSM Parameter Store | Stores application configuration. |
| S3 | Stores ticket attachments. |
| EC2 and Elastic IP | Hosts the deployed application. |

Terraform manages the AWS deployment roles and permissions in [Infra/Provision/ssm-deploy.tf](Infra/Provision/ssm-deploy.tf).

Ansible code [here](Infra/Configuration/) configures the server, Docker, Nginx and monitoring services during initial setup. GitHub Actions then handles deployments for new application changes.

### Verification

- Verified that a merge to `release` triggered the build, image push and rollout to the EC2 instance running the services.
- Confirmed the manifest workflow updated the UAT Compose file and committed the new image tag.
- The `main`/production path is configured but has not been deployed yet; all end-to-end runs so far used `release`/UAT.

### Challenges

- **OIDC authentication:** AWS authentication failed because the Terraform trust policy had an incorrect `sub` claim. Fixed by inspecting the GitHub OIDC token and updating the trust policy to match the exact immutable-ID subject format.
- **Service detection:** The workflow could not distinguish between services because both used the same Docker Hub repository. Fixed by explicitly passing the service name to the workflow.

### How AI was used

I used Kiro (model selection set to Auto) to generate and extend the GitHub Actions workflows and Terraform configuration for AWS OIDC, IAM permissions and SSM deployment.

AI helped identify and resolve the GitHub token permission and OIDC trust policy problems.

---

## Task 7: Monitoring and Incident Response

**Time spent:** 7 hours

### What I built

I added monitoring, alerting and an incident response process for the application on the EC2 VM.

All monitoring components are deployed using Ansible ([Infra/Configuration](Infra/Configuration)), so a rebuilt VM gets the same setup.

Ansible output from running the playbooks shows the successful deployment of all monitoring components:

<img src="assets/images/ansible-output.png" alt="Ansible Output" style="max-width:100%;">

| Component | Role |
|---|---|
| Prometheus | Collects and stores metrics (15 days), evaluates alert rules. |
| node-exporter | VM CPU, memory, disk and load. |
| nginx-exporter | HTTP request count and connections from Nginx `stub_status`. |
| Alertmanager | Groups, deduplicates and sends alerts by email via SMTP. |
| Grafana | Dashboards and alert view. Datasources: Prometheus, Alertmanager, Loki. |
| Loki and Alloy | Container logs collected by Alloy, aggregated by Loki and searched from Grafana. |

### Logs In Grafana
<img src="assets/images/grafana-logs.png" alt="Grafana Logs" style="max-width:100%;">

**Risk:** Application logs stored on disk are not durable and may be lost if the VM fails. In a production environment, they should be stored externally, for example in S3 or a centralized logging service.

Ansible role [deploy-prometheus](Infra/Configuration/roles/deploy-prometheus) runs the metrics containers on the shared `monitoring` Docker network.

Prometheus and Alertmanager listen on `127.0.0.1` only, and Grafana is served at `/grafana/` through Nginx.

### Grafana dashboards

The `VM overview` dashboard is provisioned from code and displays:

- CPU utilization.
- Memory utilization.
- Disk usage gauges.
- Requests per second.
- Disk I/O.
- Nginx connections.
- System load.


<img src="assets/images/grafana-vm-overview.png" alt="Grafana VM Overview Dashboard" style="max-width:100%;">

### Alerts

Rules are defined in [Infra/Configuration/roles/deploy-prometheus/templates/alert-rules.yml.j2](Infra/Configuration/roles/deploy-prometheus/templates/alert-rules.yml.j2).

Thresholds are configured through Ansible variables.

| Alert | Condition | Severity |
|---|---|---|
| HighCpuUsage / CriticalCpuUsage | CPU above 85% / 95% for 5 min | warning / critical |
| HighMemoryUsage / CriticalMemoryUsage | Memory above 85% for 5 min / 95% for 2 min | warning / critical |
| HighDiskUsage / CriticalDiskUsage | Root disk above 80% for 10 min / 90% for 5 min | warning / critical |
| DiskWillFillIn24h | Linear prediction from the last 6 hours says the disk fills within 24 hours | warning |
| MonitoringTargetDown | Any scrape target (node-exporter or nginx-exporter) down for 2 min | critical |
| HighRequestRate | Above 50 requests per second for 5 min | warning |

Sample alert rules overview:

<img src="assets/images/alertmanager-rules-overview.png" alt="Alertmanager Alerts" style="max-width:100%;">

**Alert delivery:**

- Alertmanager and Grafana send alerts by email using the SMTP settings configured by `deploy-alert-email`.
- Recipients are set with `ALERT_EMAIL_TO` in `Infra/Configuration/vars/secrets.yml`.
- Alerts also appear in Grafana and Prometheus if email delivery fails.

  <img src="assets/images/alerts-sent.png" alt="Alertmanager Alerts Overview" style="max-width:100%;">

  <img src="assets/images/alerts-sent2.png" alt="Alertmanager Alerts Overview" style="max-width:100%;">

  <img src="assets/images/alerts-sent3.png" alt="Alertmanager Alerts Overview" style="max-width:100%;">
  <img src="assets/images/alerts-sent4.png" alt="Alertmanager Alerts Overview" style="max-width:100%;">
### Incident response

Please find the [Incident Response runbook here](docs/incident-response.md).

This covers:

- Severity levels and incident roles.
- An eight-step procedure: detect, acknowledge, assess, communicate, mitigate, investigate, resolve and review.
- A playbook for every configured alert.
- Rollback using the recorded previous image tag.
- Procedures for situations where alerts stop arriving.

### Verification

- In Prometheus (`127.0.0.1:9090/targets`), checked that `node`, `nginx` and `prometheus` targets confirmed their status as up.
- In Grafana, opened `VM overview` and confirmed the panels displayed data.
- Triggered alerts using the `stress-ng` tool for CPU and confirmed the alert appeared in Grafana and arrived by email, then later showed as resolved.
- Stopped the exporter container:

```bash
cd /opt/ticketing-system/prometheus
sudo docker compose stop nginx-exporter
```

Confirmed that `MonitoringTargetDown` fired for the `nginx` job. Restarted the exporter and confirmed that the alert resolved.

Stopping host Nginx alone does not trigger this rule because Prometheus scrapes the exporter, not Nginx itself.

### How AI was used

AI assisted with:

- Building the alerting rules.
- Designing the Grafana dashboards.
- Drafting commands to ingest synthetic alerts into Alertmanager, which helped test the email delivery path without triggering real alerts.

Find the documentation in [docs/alert-email-testing.md](docs/alert-email-testing.md).

---

## Task 8: Linux Virtualization and Hypervisors

**Time spent:** 1 hour

### What I built

This task was done in my existing homelab running **Proxmox VE**, which uses **KVM/QEMU** for full virtualization.

Homelab node: `homelab` as shown below.

<img src="assets/images/homelab-node.png" alt="Homelab Node" style="max-width:100%;">


I reused the Terraform VM code from my earlier Proxmox homelab setup and adapted it for this task.

The deployment has two parts:

- **Base template:** [Infra/TASK7/cloudinitVM.sh](Infra/TASK7/cloudinitVM.sh) runs locally on the Proxmox host. It uses the `qm` CLI to create `baseVm` (VMID `8000`) from an Ubuntu 22.04 cloud image, configures cloud-init, installs the QEMU guest agent and basic tools, then converts the VM into a Proxmox template with `qm template`.
- **VM deployment:** [Infra/TASK7](Infra/TASK7) contains the Terraform configuration that clones `baseVm` and creates `devops-vm-node-01` with:
  - Ubuntu cloud-init Linux.
  - 1 vCPU, 1 GB RAM, 20 GB disk.
  - Static IP `192.168.0.83/24`, gateway `192.168.0.1`, DNS `8.8.8.8` / `1.1.1.1`.
  - SSH user `eric` with my public keys.
  - Proxmox guest agent, `onboot` and a serial console.

The usage steps and prerequisites are in [Infra/TASK7/README.md](Infra/TASK7/README.md).

### Verification

- `terraform fmt -check` and `terraform validate` pass.
- `terraform state list` tracks only `proxmox_vm_qemu.devops-vm-node-01[0]`.
- On the Proxmox host, `qm list` shows `devops-vm` after `terraform apply`.
- Confirmed SSH with `ssh eric@192.168.0.83`, then checked `hostnamectl` and `ip -4 addr`.

  <img src="assets/images/devops-vm-node-01.png" alt="DevOps VM Node 01" style="max-width:100%;">

  <img src="assets/images/devops-vm-node-01-summary.png" alt="DevOps VM Node 01 Summary" style="max-width:100%;">

### Challenges

- **Provider/schema mismatch:** The old code pinned `v3.0.1-rc2`, which Terraform rejects because of the `v` prefix, and its resource schema did not match the HCL. I moved to `3.0.2-rc04`, used the newer `cpu` block instead of the deprecated top-level `cpu_type`/`cores`/`sockets` settings, and ran `terraform init -upgrade` after the version change so Terraform downloaded the matching provider schema.

### How AI was used

I used AI to review the reused Terraform code and the template script.

It helped me identify the provider/schema mismatch. I reviewed the changes, ran `terraform validate`, `terraform fmt -check` and `bash -n`, and checked the state before keeping the result.

---

## Security

Security was considered across source control, AWS authentication, infrastructure provisioning, storage and application deployment.

### Authentication and access management

- **GitHub OIDC:** GitHub Actions authenticates with AWS using OpenID Connect and assumes an IAM role. This avoids storing permanent AWS access keys in GitHub repository secrets.
- **Short-lived credentials:** AWS credentials used by CI/CD are temporary and obtained through role assumption.
- **Least-privilege IAM:** IAM policies restrict access to the AWS services and operations required by the application and deployment workflows.
- **EC2 instance profile:** The EC2 instance uses an attached IAM role through its instance profile to access required AWS services, rather than relying on permanent access keys stored on the server.
- **Branch protection:** Pull requests and approval requirements provide an additional control over changes entering the production and release branches.

### Secrets management

- Application configuration is stored in AWS SSM Parameter Store rather than committed to the repository.
- Sensitive configuration values use the SSM `SecureString` parameter type.
- Local development uses environment files, which are excluded from version control.
- Example configuration files use the `*.example` naming convention.

### Storage security

- The attachment bucket blocks public access.
- S3 objects use SSE-S3 encryption.
- Bucket versioning is enabled.
- An HTTPS-only bucket policy denies insecure transport.
- Access logs are stored in a separate private bucket.
- IAM permissions restrict backend access to the required S3 operations.
- Presigned URLs provide temporary access to stored attachments.

### Network security

- SSH access to EC2 is restricted to my IP address.
- Security group rules restrict inbound access to the required ports.
- UFW provides an additional host-level firewall.
---

## Cost Control

Since the environment was intended for a take-home project rather than continuous production use, cost optimization was considered during deployment.

### EC2 scheduling

- EventBridge Scheduler is used to schedule EC2 stop and start operations.
- The VM can be stopped outside the required testing or demonstration periods.
- Scheduled startup allows the environment to become available when needed.

### Notifications

- SNS provides email notifications for EC2 instance state changes.
- Notifications help confirm when the VM starts or stops and provide visibility into scheduled operations.

### Monitoring and deployment considerations

- Monitoring services running on the EC2 instance are unavailable while the instance is stopped.
- CI/CD deployment workflows targeting the stopped instance are paused until the VM is running and available through SSM.
- The environment can be restarted when testing or deployment is required.

The AWS infrastructure was decommissioned with `terraform destroy --auto-approve` after testing to avoid unnecessary ongoing charges. Terraform and Ansible provide the means to recreate the environment.

<img src="assets/images/terraform-destroy.png" alt="Terraform Destroy Output" style="max-width:100%;">

Although the AWS environment has been decommissioned for cost optimization, the source code and infrastructure configurations remain available in the GitHub repository and can be used to rebuild the environment.

