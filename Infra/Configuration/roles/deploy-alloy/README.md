Deploy Alloy Role
=================
Runs Grafana Alloy in Docker on the VM. It reads the logs of every container through the Docker
socket and pushes them to Loki through the host nginx (`/loki/`, basic auth).

Variables
---------
- `LOKI_USERNAME` / `LOKI_PASSWORD`: required, same credentials as nginx basic auth (`vars/secrets.yml`).
- `loki_push_url`: default `http://<VM default IPv4>/loki/api/v1/push`.
- `alloy_instance_label`: `instance` label on every log line (default: VM hostname).

Run it after `deploy-nginx`.
