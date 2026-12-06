Deploy App Role
===============
Deploys the ticketing backend and frontend using `deployment-manifests/<env>/docker-compose.yaml`,
where `<env>` is `app_environment` (`uat` by default, or `prod`). Set it in `vars/secrets.yml`.

The compose file references `../../be/.env` and `../../be/uploads`, so the role mirrors the repo
layout under `app_dir` (default `{{ WORK_DIR }}`, else `/opt/ticketing-system`).

Requirements
------------
- Docker on the VM (`install-docker` role).
- `be/.env` on the Ansible controller (gitignored; copy `be/.env.example`). Override with `app_env_src`.

Run it before `deploy-nginx`.
