# Email alerting test guide

Step-by-step tests for the email delivery set up by the `deploy-alert-email` role. Run the commands
on the VM over SSH unless a step says otherwise. All paths assume the default
`WORK_DIR=/opt/ticketing-system`.

There are two independent delivery paths, so test both:

| Path | What handles it | How to test |
|---|---|---|
| Grafana alerts | Grafana's built-in SMTP | Contact point **Test** button (Step 4) |
| Prometheus alerts | Prometheus → Alertmanager → SMTP | `amtool alert add` (Step 5) and a real rule (Step 6) |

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

## 6. Simulate the real alert rules

These tests drive the actual rules in `templates/alert-rules.yml.j2` and deliver through Alertmanager.
Times include the rule's `for:` period plus a few seconds for evaluation.

| Alert | Simulation | Time to firing email |
|---|---|---|
| `HighCpuUsage` / `CriticalCpuUsage` | `stress-ng` CPU load | ~9–10 min (5m rate + 5m `for:`) |
| `HighMemoryUsage` | `stress-ng` memory allocation | ~5–6 min |
| `CriticalMemoryUsage` | same, above 95% | ~2–3 min (risky, see below) |
| `HighDiskUsage` | fill the root filesystem to 82% | ~10–11 min |
| `CriticalDiskUsage` | fill the root filesystem to 91% | ~5–6 min (needs a disk with ≥10 GB free headroom) |
| `MonitoringTargetDown` | stop `nginx-exporter` | ~2–3 min |
| `DiskWillFillIn24h` | shorten its `for:` (6.6) | ~1–2 min |
| 5xx responses | backend down → nginx 502 | **no rule, no email** (6.5) |

> These commands load the VM. Run one at a time, keep an SSH session open, and stop the load as soon
> as the email arrives. Do not test on a production VM without a maintenance window.

### 6.1 High CPU (`HighCpuUsage` / `CriticalCpuUsage`)

Thresholds: above 85% for 5 min (warning), above 95% for 5 min (critical).

```bash
command -v stress-ng >/dev/null || { sudo apt-get update && sudo apt-get install -y stress-ng; }

# 0 = all cores, 100% load. The rule averages CPU over 5m and then waits another 5m, so run ~12m.
sudo stress-ng --cpu 0 --cpu-load 100 --timeout 12m
```

Expected: one or both alerts fire after ~9–10 minutes and an email arrives. Stop early with `Ctrl+C`.
The alerts resolve once the load stops and the 5-minute rate window passes.

### 6.2 High memory (`HighMemoryUsage` / `CriticalMemoryUsage`)

Thresholds: above 85% for 5 min (warning), above 95% for 2 min (critical).

> Memory stress can trigger the kernel OOM killer and kill the app containers. Keep an SSH session
> open and stop immediately if the VM becomes sluggish. Using 87% targets the warning; going above
> 95% for the critical alert leaves very little headroom.

```bash
total=$(free -m | awk '/^Mem:/{print $2}')
available=$(free -m | awk '/^Mem:/{print $7}')
used_pct=$(( 100 - available * 100 / total ))
echo "Memory in use: ${used_pct}% of ${total}M"

target_used=$(( total * 87 / 100 ))                 # use 96 to test the critical alert
allocate=$(( target_used - (total - available) ))
[ "$allocate" -lt 128 ] && allocate=128

echo "Allocating ${allocate}M to reach ~87%"
sudo stress-ng --vm 1 --vm-bytes "${allocate}M" --vm-keep --timeout 8m
```

Expected: `HighMemoryUsage` fires after ~5 minutes and an email arrives. Stop with `Ctrl+C`.
Check for OOM kills with:

```bash
sudo journalctl -k --since '15 min ago' | grep -i 'out of memory\|oom-kill' || echo "no OOM kills"
```

### 6.3 High disk (`HighDiskUsage` / `CriticalDiskUsage`)

Thresholds: above 80% for 10 min (warning), above 90% for 5 min (critical).

> Never fill the filesystem completely. Leave at least 1 GB free and delete the file immediately
> after the email arrives. Filling the disk can break Loki/Prometheus/Grafana writes.

Warning test (~82%):

```bash
df -h /

read total used available <<<"$(df -B1 --output=size,used,avail / | tail -1)"
target=$(( total * 82 / 100 ))                      # use 91 for the critical alert
need=$(( target - used ))
free_after=$(( total - target ))

if [ "$free_after" -lt 1073741824 ]; then
  echo "Target leaves less than 1 GiB free; reduce the target or skip this test."
elif [ "$need" -le 0 ]; then
  echo "Already at or above the target usage; just watch the alert"
else
  echo "Writing $(( need / 1024 / 1024 )) MiB to /fill-disk.img"
  sudo fallocate -l "${need}" /fill-disk.img ||
    sudo dd if=/dev/zero of=/fill-disk.img bs=1M count=$(( need / 1024 / 1024 )) status=progress
fi

df -h /
```

Expected: `HighDiskUsage` fires after 10 minutes (or `CriticalDiskUsage` after 5 minutes when the
target is 91%) and an email arrives. Remove the file:

```bash
sudo rm -f /fill-disk.img
df -h /
```

Note: `DiskWillFillIn24h` can also fire as a side effect of this test, because the sudden growth
predicts a full disk within 24 hours.

### 6.4 Scrape target down (`MonitoringTargetDown`)

Fires after 2 minutes; does not touch the app.

```bash
cd /opt/ticketing-system/prometheus
sudo docker compose stop nginx-exporter
```

Wait 2–3 minutes. Expected: `MonitoringTargetDown` goes Pending, then Firing, and a firing email
arrives. Start the exporter again and expect a resolved email:

```bash
sudo docker compose start nginx-exporter
```

### 6.5 5xx responses — no alert rule exists

The current rules only count **total** nginx requests (`HighRequestRate`); nginx `stub_status` does
not expose status codes, so **5xx responses do not trigger an alert email**. This test only shows the
errors in the logs/Grafana.

The backend being down makes the frontend nginx return **502** (a 5xx):

```bash
cd /opt/ticketing-system

sudo docker stop ticketing-backend
for i in $(seq 1 20); do
  curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1/api/healthz
done
sudo docker start ticketing-backend
```

Expected: `502` lines from `curl`, and no alert email. Confirm in the logs:

```bash
sudo docker logs --since 10m ticketing-frontend 2>&1 | grep -E ' 50[0-9] ' | tail
```

Or in Grafana **Explore → Loki**:

```logql
{container="ticketing-frontend"} |= " 502 "
```

If you need 5xx emails, a log-based metric and an alert rule must be added first (for example an
nginx log exporter or a Loki/Grafana alert). The existing Prometheus rules cannot detect it.

### 6.6 Shorten `DiskWillFillIn24h` to fire without waiting 30 minutes

Use this if the rule is already Pending:

```bash
cd /opt/ticketing-system/prometheus

sudo sed -i 's/for: 30m/for: 1m/' rules/alerts.yml
sudo docker compose restart prometheus

# wait ~1–2 minutes for the email, then restore the rule
sudo sed -i 's/for: 1m/for: 30m/' rules/alerts.yml
sudo docker compose restart prometheus
```

Re-running the playbook also restores `rules/alerts.yml` from the template.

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
| Rule is Pending, no email | Notifications only start when Firing | Wait for the `for:` period, or use Option B in Step 6 |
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
