Deploy Alert Email Role
=======================
Sends alert notifications to email from both alerting stacks that run on the VM:

| Source | What this role sets up |
|---|---|
| Grafana (unified alerting) | `[smtp]` settings, an `email-alerts` contact point and a default notification policy that routes every alert to it |
| Prometheus Alertmanager | An `email_configs` receiver for the same SMTP server and recipients |

It runs after `deploy-prometheus` and `deploy-grafana` and does not modify their files. Instead it
writes Docker Compose [override files](https://docs.docker.com/compose/how-tos/multiple-compose-files/override/)
(`docker-compose.override.yml`) in each stack directory, so re-running the base roles keeps the
email configuration:

- Grafana gets `.env.email` (SMTP `GF_SMTP_*` variables, mode `0600`) and a mount for
  `provisioning/alerting/`.
- Alertmanager gets `alertmanager-email.yml` (mode `0600`) mounted at a separate path and used with
  `--config.file`.

The role owns `docker-compose.override.yml` in both stack directories. If you already keep your own
override file there, merge its contents instead of letting this role overwrite it.

Email is enabled automatically when `ALERT_EMAIL_TO` is set. Unset it and re-run the role (or the
playbook) to remove the override files; Alertmanager then falls back to its base configuration,
which groups alerts but does not deliver them anywhere.

Variables (`vars/secrets.yml`, see `vars/secrets.yml.example`)
---------
- `ALERT_EMAIL_TO`: recipients, comma or semicolon separated. Required to enable email.
- `ALERT_EMAIL_SMTP_HOST` / `ALERT_EMAIL_SMTP_PORT`: default `smtp.gmail.com:587`.
- `ALERT_EMAIL_SMTP_USER` / `ALERT_EMAIL_SMTP_PASSWORD`: SMTP login. For Gmail use an app password.
- `ALERT_EMAIL_FROM` / `ALERT_EMAIL_FROM_NAME`: sender address and display name. `ALERT_EMAIL_FROM`
  defaults to the SMTP user.
- `ALERT_EMAIL_REQUIRE_TLS` (default `true`) and `ALERT_EMAIL_SKIP_VERIFY` (default `false`).

Testing
---------
- Grafana: Alerting > Contact points > `email-alerts` > Test.
- Prometheus: Alerting > Contact points in Grafana, or `127.0.0.1:9093` on the VM (tunnel it over SSH).
- Alertmanager's own test: `docker compose exec alertmanager amtool check-config /etc/alertmanager/alertmanager-email.yml`.
