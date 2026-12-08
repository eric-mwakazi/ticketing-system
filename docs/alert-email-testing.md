# Email alerting test guide

Step-by-step tests for the email delivery set up by the `deploy-alert-email` role. Run the commands
on the VM over SSH unless a step says otherwise. All paths assume the default
`WORK_DIR=/opt/ticketing-system`.

There are two independent delivery paths, so test both:

| Path | What handles it | How to test |
|---|---|---|
| Grafana alerts | Grafana's built-in SMTP | Contact point **Test** button (Step 4) |
| Prometheus alerts | Prometheus → Alertmanager → SMTP | `amtool alert add` (Step 5) and the rule alerts in Step 6 |

A successful Grafana test does **not** prove Alertmanager can send email, and vice versa.

---

## 1. Confirm the configuration was deployed

```bash
ls -l /opt/ticketing-system/grafana/.env.email \
      /opt/ticketing-system/grafana/docker-compose.override.yml \
      /opt/ticketing-system/prometheus/alertmanager-email.yml \
      /opt/ticketing-system/prometheus/docker-compose.override.yml
```

All four files should exist.

Check that Alertmanager is using the email config (not the base config):

```bash
sudo docker inspect alertmanager --format '{{json .Config.Cmd}}'
```

Expected:

```json
["--config.file=/etc/alertmanager/alertmanager-email.yml","--storage.path=/alertmanager"]
```

If it shows `/etc/alertmanager/alertmanager.yml`, email alerting was not applied. Set
`ALERT_EMAIL_TO` (plus the SMTP values) in `Infra/Configuration/vars/secrets.yml` on the control
node and re-run the playbook.

Check Grafana's SMTP settings (the password is intentionally not printed):

```bash
sudo docker exec ticketing-grafana sh -c \
  'env | grep -E "^GF_SMTP_(ENABLED|HOST|USER|FROM_ADDRESS|SKIP_VERIFY)="'
```

Check the Alertmanager recipient list:

```bash
sudo grep -E 'to:|from:|smarthost:' /opt/ticketing-system/prometheus/alertmanager-email.yml
```

---

## 2. Validate the Alertmanager config

```bash
cd /opt/ticketing-system/prometheus
sudo docker compose exec alertmanager amtool check-config /etc/alertmanager/alertmanager-email.yml
```

Expected: `SUCCESS`.

> Run `docker compose` from `/opt/ticketing-system/prometheus` (or pass
> `-f /opt/ticketing-system/prometheus/docker-compose.yml`). Running it from `~` fails with
> `no configuration file provided: not found`, which is a Compose error, not an amtool error.

---

## 3. Check the current alert states (optional)

```bash
cd /opt/ticketing-system/prometheus
sudo docker compose exec alertmanager amtool alert query --alertmanager.url=http://127.0.0.1:9093
```

In Prometheus (tunnel `127.0.0.1:9090` over SSH or open Grafana > Alerting > Alert rules), confirm
rules are evaluating. A rule in **Pending** has not notified yet — notifications start when it
changes to **Firing** after its `for:` period.

---

## 4. Test the Grafana email path

1. Open Grafana (`http://<VM_IP>/grafana/`) as an admin.
2. Go to **Alerting → Contact points**.
3. Find `email-alerts` and click **Test**.
4. Check the recipient inbox.

Expected: a test notification arrives within a few seconds. If it fails, Grafana shows the SMTP
error in the dialog; also check:

```bash
sudo docker logs --since=5m ticketing-grafana | grep -iE 'smtp|email|notif' | tail -20
```

---

## 5. Test the Alertmanager email path (fast)

This injects a firing alert directly into Alertmanager, bypassing Prometheus. It exercises the same
receiver that real Prometheus alerts use.

```bash
cd /opt/ticketing-system/prometheus

sudo docker compose exec alertmanager amtool alert add \
  alertname=EmailDeliveryTest \
  severity=warning \
  --annotation=summary="Alertmanager email test" \
  --annotation=description="Fired at $(date -u +%FT%TZ)" \
  --alertmanager.url=http://127.0.0.1:9093
```

Watch the delivery in a second terminal:

```bash
cd /opt/ticketing-system/prometheus
sudo docker compose logs -f alertmanager
```

Expected log line:

```text
msg="Notify success" receiver=default integration=email
```

Expected: a firing email arrives immediately, followed by a resolved email after about 5 minutes
(Alertmanager's `resolve_timeout`).

Confirm the alert exists:

```bash
sudo docker compose exec alertmanager amtool alert query --alertmanager.url=http://127.0.0.1:9093
```

---

## 6. Fire the rules without a real scenario

These commands inject synthetic firing alerts straight into Alertmanager. Each one uses the same
`alertname`, `severity` and annotations as the matching rule in `templates/alert-rules.yml.j2`, so
routing, grouping and email delivery are exercised without loading the VM.

This tests Alertmanager delivery, not the PromQL rules: the alerts bypass Prometheus entirely and do
not appear under Grafana → Alerting → Alert rules.

Run them from anywhere: `docker exec` enters the Alertmanager container, so no `docker compose`
directory is needed.

```bash
# High CPU (warning)
sudo docker exec alertmanager amtool alert add alertname=HighCpuUsage severity=warning \
  --annotation='summary="CPU usage above 85%"' \
  --annotation='description="VM CPU usage is 91.0% for 5 minutes."' \
  --alertmanager.url=http://127.0.0.1:9093

# Critical CPU
sudo docker exec alertmanager amtool alert add alertname=CriticalCpuUsage severity=critical \
  --annotation='summary="CPU usage above 95%"' \
  --annotation='description="VM CPU usage is 97.4% for 5 minutes."' \
  --alertmanager.url=http://127.0.0.1:9093

# High memory (warning)
sudo docker exec alertmanager amtool alert add alertname=HighMemoryUsage severity=warning \
  --annotation='summary="Memory usage above 85%"' \
  --annotation='description="VM memory usage is 88.2%."' \
  --alertmanager.url=http://127.0.0.1:9093

# Critical memory
sudo docker exec alertmanager amtool alert add alertname=CriticalMemoryUsage severity=critical \
  --annotation='summary="Memory usage above 95%"' \
  --annotation='description="VM memory usage is 96.1%."' \
  --alertmanager.url=http://127.0.0.1:9093

# High disk (warning)
sudo docker exec alertmanager amtool alert add alertname=HighDiskUsage severity=warning \
  --annotation='summary="Disk usage above 80%"' \
  --annotation='description="Root filesystem is 83.5% full."' \
  --alertmanager.url=http://127.0.0.1:9093

# Critical disk
sudo docker exec alertmanager amtool alert add alertname=CriticalDiskUsage severity=critical \
  --annotation='summary="Disk usage above 90%"' \
  --annotation='description="Root filesystem is 92.4% full."' \
  --alertmanager.url=http://127.0.0.1:9093

# Disk predicted to fill within 24h
sudo docker exec alertmanager amtool alert add alertname=DiskWillFillIn24h severity=warning \
  --annotation='summary="Root filesystem predicted to fill within 24 hours"' \
  --annotation='description="Based on the last 6 hours of growth."' \
  --alertmanager.url=http://127.0.0.1:9093

# Scrape target down
sudo docker exec alertmanager amtool alert add alertname=MonitoringTargetDown severity=critical job=nginx \
  --annotation='summary="Scrape target down"' \
  --annotation='description="nginx has not responded to scrapes for 2 minutes."' \
  --alertmanager.url=http://127.0.0.1:9093

# High request rate
sudo docker exec alertmanager amtool alert add alertname=HighRequestRate severity=warning \
  --annotation='summary="Request rate above 50 req/s"' \
  --annotation='description="nginx is serving 62.3 requests per second."' \
  --alertmanager.url=http://127.0.0.1:9093
```

Each command prints a one-line confirmation, and the alert shows as `active`:

```bash
sudo docker exec alertmanager amtool alert query --alertmanager.url=http://127.0.0.1:9093
```

Email is sent after the 30-second group wait. Because the route groups by `alertname`, each alert
produces its own email. With no further updates the alerts resolve after Alertmanager's
`resolve_timeout` (5 minutes), which produces the resolved emails.

Watch delivery:

```bash
sudo docker logs -f alertmanager
```

Expected:

```text
msg="Notify success" receiver=default integration=email
```

### 6.1 Fire only the alerts you need

Copy a single command from the block above. For example, to test only the memory warning:

```bash
sudo docker exec alertmanager amtool alert add alertname=HighMemoryUsage severity=warning \
  --annotation='summary="Memory usage above 85%"' \
  --annotation='description="VM memory usage is 88.2%."' \
  --alertmanager.url=http://127.0.0.1:9093
```

### 6.2 5xx responses

There is no 5xx rule in the current rule set, so there is no real alert to fire. The nginx
`stub_status` exporter exposes only request counts, and `HighRequestRate` alerts on volume, not on
status codes.

To check how a 5xx-style alert looks in an email, inject a synthetic one (clearly not a real rule):

```bash
sudo docker exec alertmanager amtool alert add alertname=High5xxRate severity=warning \
  --annotation='summary="5xx responses above threshold"' \
  --annotation='description="Synthetic 5xx alert; no Prometheus rule produces this."' \
  --alertmanager.url=http://127.0.0.1:9093
```

If you need this to fire from real traffic, add a 5xx metric and rule first (for example an nginx log
exporter or a Loki/Grafana alert). The current Prometheus rules cannot detect 5xx responses.

---

## 7. If no email arrives

Check the sender first:

```bash
cd /opt/ticketing-system/prometheus
sudo docker compose logs --since=15m alertmanager | grep -iE 'notify|email|smtp|auth|tls|error'
sudo docker logs --since=15m ticketing-grafana | grep -iE 'smtp|email|notif|error'
```

| Symptom | Likely cause | Fix |
|---|---|---|
| Grafana **Test** works, `amtool`/real alerts do not | Alertmanager is still on the base config | Check `.Config.Cmd` in Step 1; re-run the playbook with `ALERT_EMAIL_TO` set |
| `no configuration file provided: not found` | `docker compose` run outside the compose directory | `cd /opt/ticketing-system/prometheus` first |
| Rule is Pending, no email | Notifications only start when Firing | Wait for the `for:` period, or inject the alert synthetically (Step 6) |
| `535-5.7.8 Username and Password not accepted` (Gmail) | Regular password used, or 2FA/app password missing | Create a Google **App password** and set `ALERT_EMAIL_SMTP_PASSWORD` |
| `connection refused` / timeout to SMTP | Wrong host/port or egress blocked | Check `ALERT_EMAIL_SMTP_HOST`/`ALERT_EMAIL_SMTP_PORT`; use port `587` with STARTTLS |
| `x509: certificate signed by unknown authority` | Private CA / TLS interception | Only then set `ALERT_EMAIL_SKIP_VERIFY: true` |
| Files in Step 1 are missing | `ALERT_EMAIL_TO` was unset or playbook not re-run | Set it in `vars/secrets.yml` on the control node and re-run |
| Emails in spam or not delivered | Recipient filtering / SPF/DMARC | Check spam; allow the sender; use a From address your SMTP server is allowed to send for |

Notes:

- Gmail requires **2-Step Verification** and an **app password**. The normal account password will
  not work.
- `ALERT_EMAIL_TO` accepts multiple addresses separated by commas or semicolons.
- Alertmanager email and Grafana email use the same SMTP settings but are configured in different
  places; changing `vars/secrets.yml` requires re-running the playbook.
