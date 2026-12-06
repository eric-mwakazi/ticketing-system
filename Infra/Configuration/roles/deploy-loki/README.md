Deploy Loki Role
================
Deploys Grafana Loki (single binary, filesystem storage) on the target VM with Docker Compose.

Requires Docker on the VM (see the `install-docker` role).

Variables (see `defaults/main.yml`)
-----------------------------------
- `loki_dir`: install directory (default `{{ WORK_DIR }}/loki`)
- `loki_image`: Loki image tag
- `loki_bind_address` / `loki_http_port`: host binding (default `127.0.0.1:3100`)
- `loki_retention_period`: log retention (default `744h`, 31 days)

Loki listens on localhost only and is exposed through nginx at `/loki/` with basic auth.
The `templates/nginx/ticketing-system.conf` site config contains the `/loki/` location. The role
writes `/etc/nginx/loki.htpasswd` from `LOKI_USERNAME` / `LOKI_PASSWORD`. Reload nginx after
deploying the site config.

Alloy reads the push URL from `LOKI_URL`, so set it to `http://<VM_IP>/loki/api/v1/push`.

Usage
-----
Add `deploy-loki` to the `roles:` list in `main.yml`, after `install-docker`.
