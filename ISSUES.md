# Issues to Fix

List of inaccuracies, broken references, stale claims, coverage gaps and tidy-ups found while reviewing `TASK-DOCUMENTATION.md` and the docs/config it references. No code or docs have been changed — this is a checklist.

**Priority:** `P0` = incorrect or destructive, `P1` = broken link / misleading claim, `P2` = task coverage or clarity gap, `P3` = formatting and polish.

---

## P0 — Correctness and safety

- [x] **`force_destroy` documented as safe, but actually destructive. — resolved (docs updated).**
  `Infra/Provision/README.md` (lines 174, 274) said `force_destroy` defaults to `false`, but `Infra/Provision/variables.tf` (line 65) sets `default = true`.
  *Decision:* kept `default = true` for this disposable take-home environment so `terraform destroy` removes every object, version, delete marker and access log and leaves nothing billable behind. The README now states the default is `true`, explains the rationale and the irreversibility trade-off, and calls out that production should use `false` / `prevent_destroy`. (For production, change the default to `false` and opt in via `terraform.tfvars` instead.)

- [x] **Old object versions expire in 1 day, docs say 30. — resolved.**
  `variables.tf` now defaults `noncurrent_version_days` to `30`, matching the README statement and variables table.

- [x] **Prod manifest tracker does not exist, so production rollback is undefined. — resolved.**
  `.github/workflows/update-image.yml` derives `TRACKER_FILE="$(dirname "$FOUND")/prod_images_trucker.yaml"`. Only `deployment-manifests/uat/prod_images_trucker.yaml` existed.
  *Context:* production (`main`) has never been deployed; everything so far ran on `release`/UAT.
  *Fix applied:* added `deployment-manifests/prod/prod_images_trucker.yaml` seeded with the current prod manifest tags, and documented both environment trackers and the fact that prod is not yet deployed in `TASK-DOCUMENTATION.md` and `docs/incident-response.md`. The workflow also creates the tracker if missing.

- [x] **`MonitoringTargetDown` verification test is wrong. — resolved (docs updated).**
  The rule is `up == 0` and Prometheus scrapes `nginx-exporter:9113`, not host nginx, so stopping host nginx does not fire it.
  *Fix applied:* the verification step now stops `nginx-exporter` and confirms the `nginx` job alert fires and recovers. The alert table now names the actual targets, and Limitations note there is no `NginxDown` rule (adding one on `nginx_up == 0` remains optional if host nginx downtime must page).

- [x] **Same nginx mistake in the incident runbook. — resolved.**
  The runbook row now says the `nginx` job means `nginx-exporter` is down or cannot reach the host `stub_status` endpoint, with exporter checks first and host-nginx checks as a secondary step.

- [x] **`MonitoringTargetDown` for job `prometheus` cannot work as described. — resolved.**
  The runbook no longer lists `prometheus` as an alert rule. It now has a separate "Prometheus itself unreachable (no rule fires)" row driven by an external uptime check/dead-man's-switch, plus a note that no rule evaluates while Prometheus is down.

---

## P1 — Broken links and misleading claims

- [x] **Broken manifest link in Task 6. — resolved.**
  `TASK-DOCUMENTATION.md` (line 137) linked to `deployment-manifests/prod_images_trucker.yaml`, which does not exist.
  *Fix applied:* now links to both the UAT and production trackers, and notes that only UAT has been deployed end-to-end.

- [x] **Alertmanager delivery description is stale. — resolved.**
  `TASK-DOCUMENTATION.md` now says Alertmanager "Groups, deduplicates and sends alerts by email via SMTP."

- [x] **`Infra/Configuration/README.md` role table points at the wrong compose file. — resolved.**
  The `deploy-app` row now documents `deployment-manifests/<env>/docker-compose.yaml` with `uat` as the default.

- [x] **Incident-runbook rollback edits the wrong manifest. — resolved.**
  "Bad deploy" now selects the tracker and manifest per environment (UAT vs prod) and explains that prod has not been deployed yet.

- [x] **Grafana datasource claim is incomplete. — verified, claim was correct.**
  Alertmanager **is** provisioned: `roles/deploy-grafana/templates/prometheus-datasource.yml.j2` defines both the Prometheus and Alertmanager datasources, and `tasks/main.yml` deploys that file. The wording in `Infra/Configuration/README.md` was expanded to mention the Alertmanager datasource explicitly; no code change needed.

- [x] **Task 7 ending was truncated. — resolved.**
  Restored the verification sentence ("I reviewed the changes, ran `terraform validate`, `terraform fmt -check` and `bash -n`, and checked the state before keeping the result.") and added the trailing newline at EOF.

---

## P2 — Task coverage gaps

| Task | Gap |
|---|---|
| Task 1 — Version Control | **Resolved.** Time now states it includes building the app; added a requirement-to-evidence table covering the app + relational DB, commit history, remote push and secure integration; documented branch/commit conventions. Tags/releases and PR/issue templates are not required by the brief. |
| Task 2 — Docker | Add run commands, service/topology table, image-size or `.dockerignore` note, and an explicit verification section. |
| Task 3 — Cloud Infrastructure | Document VPC/subnet (default VPC), instance type (`t3.micro`), AMI lookup, EBS, IMDSv2, and the default-VPC destroy caveat. Mention the EventBridge stop/start schedule and SNS notifications, which are not covered. |
| Task 4 — Storage and Networking | "Networking" half is missing. The repo uses the **default VPC** (`Infra/Provision/default-vpc.tf`), not a dedicated VPC. Either implement a dedicated VPC/subnets/route tables or document the default-VPC decision and its limitations. Add a verification section. |
| Task 5 — IaC | Folded into Task 3, so the numbering jumps 3 → 4 → 6. Add Terraform file layout, `init/plan/apply/destroy`, variables/outputs, remote-state vs local-state trade-off, and destroy behavior. |
| Task 6 — CI/CD | Document required GitHub repository variables (`AWS_DEPLOY_ROLE_ARN`, `AWS_REGION`, `SSM_INSTANCE_ID`, `APP_DIR`) and add a production verification section. Prod manifest still uses floating `be-prod`/`fe-prod` tags (prod has not been deployed); explain pinning and first-deploy behavior. |
| Task 7 — Monitoring | Fix stale Alertmanager line and nginx test (P0/P1). No 5xx/error-rate alert and no external health probe; consolidate these under Limitations. |
| Linux Virtualization | Duplicate `## Task 7` heading. Add conceptual hypervisor/KVM content if the brief expects it, a diagram, and a clearer task name/number. |

- [ ] **Duplicate and skipped task numbers.**
  `TASK-DOCUMENTATION.md` has two `## Task 7` headings (Monitoring; Linux Virtualization) and folds Task 5 into Task 3. Renumber (e.g. Task 8 for virtualization, or mark it "Bonus Task" if that is how the brief labels it) and split Task 5 into its own section.

- [ ] **Task 4 networking claim.**
  If the brief required VPC/networking design, the current default-VPC implementation does not satisfy it. Decide: implement a dedicated VPC, or document why the default VPC is used and what that means (shared tenancy, destroy behavior, no custom route tables).

- [ ] **Root `README.md` is empty.**
  It contains only `# ticketing-system`. Add a short project summary and links to `TASK-DOCUMENTATION.md`, `Infra/Provision/README.md`, `Infra/Configuration/README.md` and `docs/`.

- [ ] **`Infra/Provision/README.md` starts mid-sentence.**
  Line 15 goes straight into "Terraform for the backend's file storage…" with no intro heading after the Git notes. Add an intro/overview heading.

- [ ] **Uncommitted `Infra/Configuration/main.yml` change.**
  The working tree re-enables `apt update`/`dist-upgrade` and base-package installs in `pre_tasks`. Confirm this is intentional and commit it, or revert it — an unattended `dist-upgrade` can break a working VM.

- [ ] **Uncommitted `docs/alert-email-testing.md`.**
  The rewritten synthetic-alert guide is not committed. Commit it with the Task 7 doc updates.

---

## P3 — Documentation tidy-ups

- [ ] **Typos** in `TASK-DOCUMENTATION.md`:
  - `developemnt` → `development` (line 18)
  - `utitlised` → `utilised` / `utilized` (line 63)
  - `crashiing` → `crashing` (line 73)
  - `uplaod` → `upload` (line 73)
  - `requirments` → `requirements` (line 98)
  - `existig` → `existing` (line 246)
  - Check for `minuntes` and `recieve` if they appear in newer edits.

- [ ] **Inconsistent time labels.** Use `**Time spent:**` per task and `**Total time spent:**` only once at the top. Currently Task 7 uses `Total time spent` per section.

- [ ] **Top status block formatting.** Replace `**N/B**:` + `<br>` with a normal blockquote, e.g.:
  > **Status:** The EC2 environment is decommissioned for cost reasons and can be rebuilt from Terraform and Ansible.

- [ ] **Heading spacing.** Add a blank line after every `## Task …` heading before the time line and before `### What I built`; inconsistent today.

- [ ] **Uneven `<br>` usage** in Task 7 (some paragraphs use `<br>`, others do not). Use normal Markdown paragraphs/lists.

- [ ] **Add a table of contents.**

- [ ] **Add a time breakdown table** matching the 36 h total: 16 + 2 + 4 + 3 + 3 + 7 + 1.

- [ ] **Add "Repository layout" / "Architecture overview"** (Mermaid or bullets): GitHub Actions → Docker Hub → SSM Run Command → EC2; Terraform and Ansible around it.

- [ ] **Add a "Rebuild / run" section:**
  ```bash
  cd Infra/Provision && terraform init && terraform apply
  cd ../Configuration && ansible-playbook -i inventory/servers_inventory main.yml
  ```

- [ ] **Add a deliverables checklist** mapping each task to its evidence file/command.

- [ ] **Reword the `TODO`** at `TASK-DOCUMENTATION.md:234` as a "Next step" under Limitations.

- [ ] **Add a Security section:** OIDC, SSM SecureString, least-privilege IAM, instance profile instead of permanent keys, private S3, HTTPS-only policy.

- [ ] **Add a Cost-control section:** EventBridge Scheduler stop/start, SNS state emails, monitoring/CI deploys paused while the VM is stopped.

- [ ] **Consolidate Limitations:** no external `/api/healthz` probe, no 5xx/error-rate alert, app logs stored on disk, default VPC instead of dedicated VPC, local Terraform state.

- [ ] **Add a time/verification log** linking Bygging CI runs, Grafana dashboard, and a successful deploy. There are no screenshots or run links in the repo, which weakens the verification claims.

---

## Low-priority / optional

- [ ] The tracker file is misspelled `prod_images_trucker.yaml` (tracker → trucker). Renaming touches `update-image.yml`, `docs/incident-response.md` and the doc link; rename only if you want consistency.
- [ ] Add a root `.gitignore` for OS/editor files even though secrets, venvs, caches, uploads and Terraform artifacts are already covered by per-directory `.gitignore` files (no Terraform state is tracked).
- [ ] Standardise capitalisation: "Infrastructure as code (IaC)" → "Infrastructure as Code (IaC)".
- [ ] `TASK-DOCUMENTATION.md` line 137 combines the tracker link with a long sentence; split it for readability.

---

## Suggested order

1. P0 correctness/safety (bucket deletion, retention, prod tracker, alert verification).
2. P1 broken links and stale claims.
3. Split/renumber tasks and fill the Task 4 networking and Task 5 IaC gaps.
4. P3 formatting, typos, README and standalone doc fixes.
