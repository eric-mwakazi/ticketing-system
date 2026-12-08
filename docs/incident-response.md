# Incident response runbook

For the ticketing system on the EC2 VM. Alerts come from Prometheus through Alertmanager and from
Grafana, are delivered by email, and are also visible in Grafana (`/grafana/`, Alerting > Alert rules)
and at `127.0.0.1:9090/alerts` on the VM.

## Severity

| Level | Meaning | Alert label | Response target |
|---|---|---|---|
| SEV1 | The app is down or unusable for everyone, or data is at risk. | `severity: critical` | Start now, any hour. |
| SEV2 | Degraded: slow, errors for some users, a resource close to its limit. | `severity: warning` that keeps firing or gets worse | Within working hours, same day. |
| SEV3 | No user impact yet, needs follow-up. | A warning that cleared by itself | Next working day. |

Anyone can raise the level. When unsure, pick the higher one.

## Roles

With a small team one person can hold several roles, but name them.

- **Incident lead**: owns the incident, decides, keeps the timeline. Usually the first person to respond.
- **Responder**: investigates and applies fixes.
- **Communicator**: tells users and stakeholders what is happening (for SEV1, at the start and every 30 minutes).

## Procedure

1. **Detect.** An alert arrives, or a user reports a problem. Check the alert email or Grafana.
2. **Acknowledge.** Say in the team channel who is looking at it. Note the time. Write the start of a timeline.
3. **Assess.** Open the `VM overview` dashboard. Is the app reachable (`http://<VM_IP>/`, `/api/healthz`)? Which resource is wrong? Did anything change in the last hour (deploy, config)? Set the severity.
4. **Communicate.** For SEV1 and SEV2, post a short status: what users see, that you are investigating, when the next update comes.
5. **Mitigate first.** Restore service before finding the root cause. Prefer the safest reversible action: roll back, restart a container, free disk space.
6. **Investigate.** Use logs in Grafana (Explore > Loki, filter by `container`), then metrics. Change one thing at a time and write it in the timeline.
7. **Resolve.** Confirm the alert resolved (Grafana shows a "Resolved" event) and the app works end to end: log in, open a ticket, upload a file.
8. **Review.** For SEV1, and for any SEV2 that repeated, write a blameless post-mortem within 3 working days (template below).

## Alert playbooks

First checks on the VM (`ssh` in, or use SSM Session Manager):

```bash
docker ps -a                              # which containers are up
docker stats --no-stream                  # CPU and memory per container
df -h /                                   # disk
free -h; uptime                           # memory, load
docker logs --tail 100 ticketing-backend  # recent backend logs
```

| Alert | Likely causes | What to do |
|---|---|---|
| `HighCpuUsage` / `CriticalCpuUsage` | Traffic spike, runaway process, a container stuck in a loop. | `docker stats` to find the container. Look at its logs and at request rate on the dashboard. Restart it (`docker restart <name>`). If load is real traffic, resize the instance. |
| `HighMemoryUsage` / `CriticalMemoryUsage` | Memory leak, container limits too low, too many processes. | `docker stats`, then restart the largest container. Backend is limited to 512M and frontend to 128M in the compose file; a container hitting its limit is restarted by Docker (check `docker inspect <name>` for OOMKilled). Resize or raise limits if it repeats. |
| `HighDiskUsage` / `CriticalDiskUsage` / `DiskWillFillIn24h` | Docker images and logs, Loki or Prometheus data, uploads. | `docker system df`, then `docker image prune -a` for unused images. Check `du -sh /opt/ticketing-system/*` and `/var/lib/docker`. Lower `loki_retention_period` or `prometheus_retention` in the role defaults and re-run the playbook. Grow the EBS volume if it keeps growing. |
| `MonitoringTargetDown` (job `nginx`) | `nginx-exporter` container is down, or it cannot reach the host nginx `stub_status` endpoint. | Check the exporter first: `docker logs nginx-exporter`, confirm it is running, and verify `nginx_status_url` / the `stub_status` config. Restart it with the Prometheus compose stack. If host nginx is actually down the app is also unreachable, so check `systemctl status nginx` and `nginx -t` as well. |
| `MonitoringTargetDown` (job `node`) | `node-exporter` container stopped or unreachable. | `cd /opt/ticketing-system/prometheus && docker compose up -d node-exporter`. The app itself may be fine. |
| Prometheus itself unreachable (no rule fires) | Prometheus container down, host down, or the monitoring network is broken. | No Prometheus rule can fire while Prometheus is down, so this must come from an external uptime check or dead-man's-switch. Restore the stack with `cd /opt/ticketing-system/prometheus && docker compose up -d`. |
| `HighRequestRate` | Real traffic spike, crawler, abuse. | Check the requests panel and nginx logs. If it is abuse, block the source IP in the security group or nginx. If it is real traffic, watch CPU and memory. |
| Backend errors in logs, no alert | Bad deploy, database problem. | See "Bad deploy" below. |

> Prometheus cannot alert on its own downtime: while it is down, no rule is evaluated. A Prometheus outage must be detected by an external check, not by `MonitoringTargetDown`.

### Bad deploy

Every deploy writes the previous and latest image tags to the manifest tracker for that environment, so a
rollback is a deploy of the previous tag.

1. Pick the tracker for the environment you are rolling back and find the `previous` image tag for the affected service:
   - UAT (`release`): [uat/prod_images_trucker.yaml](../deployment-manifests/uat/prod_images_trucker.yaml)
   - Production (`main`): [prod/prod_images_trucker.yaml](../deployment-manifests/prod/prod_images_trucker.yaml)
2. Put the tag back in that environment's manifest (UAT: [uat/docker-compose.yaml](../deployment-manifests/uat/docker-compose.yaml), production: [prod/docker-compose.yaml](../deployment-manifests/prod/docker-compose.yaml)) through a revert commit, and let the pipeline deploy it. In an emergency, edit the manifest on the VM, run `docker compose up -d` in the same directory, then commit the same change.
3. Confirm `/api/healthz` returns 200 and the alert resolves.

Production has not been deployed yet; only the `release`/UAT path has been exercised end-to-end. The
production tracker therefore still holds the initial floating `be-prod`/`fe-prod` tags rather than a
deployed SHA.

### No alert emails arrive

- Check Alertmanager: `docker logs alertmanager` (look for SMTP or connection errors).
- Test the Grafana contact point: Alerting > Contact points > `email-alerts` > Test.
- Confirm `ALERT_EMAIL_TO` and the `ALERT_EMAIL_SMTP_*` values in `Infra/Configuration/vars/secrets.yml`, then re-run the playbook.
- Alerts still show in Grafana and Prometheus when email delivery fails.

## Post-mortem template

Blameless: describes what happened and what the system allowed, not who erred.

```
# Incident: <short title>   Date: <date>   Severity: <SEV>
Lead: <name>   Duration: <start> to <end>

## Summary
One paragraph: what users saw and for how long.

## Timeline (UTC)
- hh:mm  Alert <name> fired / user reported
- hh:mm  Acknowledged by <name>
- hh:mm  <action taken and result>
- hh:mm  Service restored

## Root cause
What actually failed, and why it was possible.

## What went well / what did not
- ...

## Action items
| Action | Owner | Due |
|---|---|---|
| e.g. Add alert for X | | |
```

## Reliability targets (starting points)

These are targets to review once there is real traffic, not alerts that exist today.

- Availability of the app: 99.5% a month (about 3.6 hours of downtime).
- Time to acknowledge a SEV1: 15 minutes. Time to mitigate: 1 hour.
