# Task 7 — Linux VM on Proxmox (KVM)
This folder contains Terraform and a helper shell script that deploy a single Ubuntu
cloud-init virtual machine on **Proxmox VE**. Proxmox VE is a Debian-based Linux
hypervisor that uses **KVM/QEMU** for full virtualization.

Terraform clones a Proxmox template, injects SSH public keys, assigns a static IP
address, and sets the VM's CPU, memory, and disk allocation.

## Configuration

### Variables (`variables.tf`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `pm_api_url` | yes | — | Proxmox API URL, e.g. `https://192.168.0.2:8006/api2/json` |
| `pm_api_token_secret` | yes | — | Proxmox API token secret (marked sensitive) |
| `pm_api_token_id` | yes | — | Proxmox API token ID, e.g. `root@pam!vm-deployer` |
| `ciuser` | no | `eric` | Cloud-init user created on the VM |
| `ssh_keys` | yes | — | List of SSH public keys authorized for `ciuser` |
| `nameserver` | no | `8.8.8.8 1.1.1.1` | Space-separated DNS servers assigned to the VM |
| `START_VMID` | no | `802` | Base VMID; the DevOps VM gets `START_VMID + 7` |
| `devops-vm-node-01` | no | `1` | Number of DevOps VMs to create |

### `terraform.tfvars`

`terraform.tfvars` is git-ignored. Create or edit it locally with your own values:

```hcl
pm_api_url          = "https://YOUR_PROXMOX_IP:8006/api2/json"
pm_api_token_id     = "root@pam!vm-deployer"
pm_api_token_secret = "YOUR-TOKEN-SECRET"

ssh_keys = [
  "ssh-rsa AAAA... user@example"
]

# Optional overrides
# ciuser     = "eric"
# nameserver = "8.8.8.8 1.1.1.1"
# START_VMID = 802
# devops-vm-node-01  = 1
```

Do not commit `terraform.tfvars` or `terraform.tfstate`; both are covered by
`.gitignore`.

---

## How to use

1. **Prerequisites on the Proxmox host**
   - Proxmox VE with KVM enabled.
   - A cloud-init-ready Ubuntu template named **`baseVm`** built with
     `cloudinitVM.sh`.
   - An Ubuntu cloud image at
     `/var/lib/vz/template/iso/jammy-server-cloudimg-amd64.img`.
   - Storage named `local-lvm`, bridge `vmbr0`, pool `devops-vm`, and a node named
     `homelab` (all referenced directly in `devops-vm.tf`).
   - A Proxmox API token with permission to create/clone VMs.
   - A `192.168.0.0/24` network with gateway `192.168.0.1`.

2. **Build the `baseVm` template**

   On the Proxmox host, as root:

   ```bash
   scp cloudinitVM.sh root@PROXMOX_HOST:/root/
   ssh root@PROXMOX_HOST 'CI_PASSWORD="choose-a-password" bash /root/cloudinitVM.sh'
   ```

   The script is idempotent only in the sense that it refuses to overwrite an existing
   VMID unless `FORCE=1` is set.

3. **Initialise and review**

   ```bash
   terraform init
   terraform validate
   terraform plan
   ```

4. **Apply**

   ```bash
   terraform apply
   ```

5. **Connect over SSH**

   ```bash
   ssh eric@192.168.0.83
   ```

   The static IP is assigned by cloud-init on first boot, so allow some time for the
   VM to finish booting before connecting.

6. **Destroy**

   ```bash
   terraform destroy
   ```

---

## Verification

```bash
terraform validate        # passes locally without contacting Proxmox
terraform state list      # should list only devops-vm-node-01[0]
qm list                   # on the Proxmox host
ssh eric@192.168.0.83 'hostnamectl && ip -4 addr'
```

`terraform plan` and `terraform apply` require the Proxmox API to be reachable.
