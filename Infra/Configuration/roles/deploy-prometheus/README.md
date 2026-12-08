Deploy Prometheus Role
======================
Runs the metrics stack in Docker on the shared `monitoring` network:

| Container | Purpose |
|---|---|
| `prometheus` | Stores metrics, evaluates alert rules. `127.0.0.1:9090` |
| `node-exporter` | VM CPU, memory, disk, load (reads the host through `/` mounted read-only) |
| `nginx-exporter` | HTTP request counts and connections from nginx `stub_status` |
| `alertmanager` | Groups alerts; email delivery is configured by `deploy-alert-email`. `127.0.0.1:9093` |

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

Requires the `/nginx_status` location in `templates/nginx/ticketing-system.conf` (deploy-nginx).
Run it after `deploy-loki` and before `deploy-grafana`.

`deploy-alert-email` adds a `docker-compose.override.yml` in this role's directory that mounts its
own Alertmanager config at `--config.file`. Docker Compose picks it up automatically, so leave it in
place when re-running this role; `alertmanager.yml` here stays the base config.
