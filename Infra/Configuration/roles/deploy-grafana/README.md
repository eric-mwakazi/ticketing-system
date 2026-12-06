Deploy Grafana Role
===================
Runs Grafana in Docker, served at `http://<VM_IP>/grafana/` through the host nginx.
A Loki datasource is provisioned automatically (Grafana reaches Loki by container name over the
shared `monitoring` docker network).

Variables
---------
- `GRAFANA_ADMIN_USER` / `GRAFANA_ADMIN_PASSWORD`: required (`vars/secrets.yml`).
- `grafana_http_port`: host port, default `3001` (3000 is the frontend). Localhost only.

Run it after `deploy-loki` and before `deploy-nginx`.
