# Ticketing System configuration (Ansible)

Configures the VM that runs the ticketing system, Loki, Alloy, Prometheus and Grafana.

## What gets deployed

| Role | Result |
|---|---|
| `install-docker` | Docker Engine and the compose plugin |
| `deploy-loki` | Loki on `127.0.0.1:3100` |
| `deploy-prometheus` | Prometheus, node-exporter, nginx-exporter, Alertmanager (VM CPU/RAM/disk, requests, alerts) |
| `deploy-grafana` | Grafana on `127.0.0.1:3001`, Loki, Prometheus and Alertmanager datasources, `VM overview` dashboard |
| `deploy-app` | Backend (`:8000`) and frontend (`:3000`) from `deployment-manifests/<env>/docker-compose.yaml` (`uat` by default) |
| `deploy-nginx` | Host nginx, routes below |
| `deploy-alloy` | Alloy, ships container logs to Loki |
| `deploy-alert-email` | Email alerts from Grafana (contact point + default policy) and Alertmanager |

Host nginx (`templates/nginx/ticketing-system.conf`):

| URL | Target |
|---|---|
| `http://<VM_IP>/` (including `/api/`, `/files/`) | frontend container |
| `http://<VM_IP>/grafana/` | Grafana |
| `http://<VM_IP>/loki/` | Loki, basic auth |

## Prerequisites
- SSH access to the VM, set in `inventory/servers_inventory`. Host key checking is disabled there.
- `be/.env` (copy `be/.env.example`). It is gitignored.
- `vars/secrets.yml` (copy `vars/secrets.yml.example`). It is gitignored.

## Install Ansible
Run Ansible on your own machine (the control node), from a checkout of the whole repo.

Ubuntu/Debian:
```bash
sudo apt update
sudo apt install -y software-properties-common
sudo add-apt-repository --yes --update ppa:ansible/ansible
sudo apt install -y ansible
```

Or with pip in a virtual environment (any OS):
```bash
python3 -m venv ~/.venvs/ansible
source ~/.venvs/ansible/bin/activate
pip install ansible
```

Then install the collections the roles use and check the install:
```bash
ansible-galaxy collection install ansible.posix community.general
ansible --version
```

## Run
1. Set the VM address and key in `inventory/servers_inventory`.
2. Create the secrets and backend env files:
   ```bash
   cd Infra/Configuration
   cp -n vars/secrets.yml.example vars/secrets.yml    # set LOKI_*, GRAFANA_* and optional ALERT_EMAIL_* values
   cp -n ../../be/.env.example ../../be/.env          # set backend values (-n keeps an existing file)
   ```
3. Check that the playbook parses and the VM is reachable:
   ```bash
   ansible-playbook -i inventory/servers_inventory main.yml --syntax-check
   ansible -i inventory/servers_inventory configurevm -m ping
   ```
4. Deploy:
   ```bash
   ansible-playbook -i inventory/servers_inventory main.yml
   ```
   To run only some roles, add `--start-at-task` or comment roles out in `main.yml`.

When it finishes, open `http://<VM_IP>/` (app) and `http://<VM_IP>/grafana/` (Grafana).


## Layout
```
Infra/Configuration/
├── main.yml
├── inventory/servers_inventory
├── vars/secrets.yml.example
├── templates/nginx/ticketing-system.conf
└── roles/
    ├── install-docker/
    ├── deploy-loki/
    ├── deploy-grafana/
    ├── deploy-app/
    ├── deploy-nginx/
    ├── deploy-alloy/
    └── deploy-alert-email/
```
