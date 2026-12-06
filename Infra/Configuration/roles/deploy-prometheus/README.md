Deploy Prometheus Role
======================
Runs the metrics stack in Docker on the shared `monitoring` network:

| Container | Purpose |
|---|---|
| `prometheus` | Stores metrics, evaluates alert rules. `127.0.0.1:9090` |
| `node-exporter` | VM CPU, memory, disk, load (reads the host through `/` mounted read-only) |
| `nginx-exporter` | HTTP request counts and connections from nginx `stub_status` |
| `alertmanager` | Groups alerts and posts them to the backend (shown on the app's Alerts page). `127.0.0.1:9093` |

Grafana (`deploy-grafana`) has Prometheus and Alertmanager datasources and a `VM overview`
dashboard provisioned.

Alerts (`templates/alert-rules.yml.j2`): CPU, memory and disk usage at warning and critical
levels, disk predicted to fill within 24h, a scrape target down, and a high request rate.
View them in Grafana under Alerting > Alert rules, or at `127.0.0.1:9090/alerts`.

Variables
---------
- Thresholds: `alert_cpu_*_percent`, `alert_memory_*_percent`, `alert_disk_*_percent`,
  `alert_request_rate_per_second`.
- `prometheus_retention`: default `15d`.
- `ALERT_WEBHOOK_API_KEY` (optional, `vars/secrets.yml`): API key Alertmanager sends to the backend.
  Admins make keys in the app (Alerts > API keys) with a lifetime of a day, week, month or a custom
  date. Unset means alerts fire but nothing is delivered. When a key expires, deliveries fail with
  401, so make a new key, update `vars/secrets.yml` and re-run the playbook.
- `ALERT_WEBHOOK_URL` (optional): default is the backend on this VM.

Requires the `/nginx_status` location in `templates/nginx/ticketing-system.conf` (deploy-nginx).
Run it after `deploy-loki` and before `deploy-grafana`.
