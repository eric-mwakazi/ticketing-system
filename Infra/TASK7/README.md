# Task 7 — Linux VM on Proxmox (KVM)

This folder contains Terraform and a helper shell script that deploy a single Ubuntu
cloud-init virtual machine on **Proxmox VE**. Proxmox VE is a Debian-based Linux
hypervisor that uses **KVM/QEMU** for full virtualization, so this satisfies the task
requirement to use KVM or another hypervisor.

Terraform clones a Proxmox template, injects SSH public keys, assigns a static IP
address, and sets the VM's CPU, memory, and disk allocation.

## 📁 Folder contents

```text
.
├── provider.tf            # Proxmox provider and API/logging configuration
├── variables.tf           # Input variables (API credentials, SSH keys, VM count/ID)
├── devops-vm.tf           # The single proxmox_vm_qemu resource that is deployed
├── terraform.tfvars       # Local values (ignored by git; contains the API token)
├── cloudinitVM.sh         # Builds the Ubuntu cloud-init template "baseVm"
├── .terraform.lock.hcl    # Provider lock file (created by terraform init)
├── .gitignore             # Excludes state, tfvars, logs, and Terraform caches
└── README.md              # This documentation
```

> The current configuration defines **one VM only** (`devops_vm`). It does not
> define master, worker, bastion, or proxy nodes.

---

## 🔧 What the code currently does

| Item | Value in code |
|---|---|
| Hypervisor | Proxmox VE (KVM/QEMU), `Telmate/proxmox` provider `3.0.2-rc04` |
| VM resource | `proxmox_vm_qemu.devops_vm` |
| Count | `var.devops_vm` (default `1`) |
| VM name | `devops-vm-node-01` |
| VMID | `START_VMID + index + 7` → `809` by default (`START_VMID = 802`) |
| Source template | Hard-coded clone of `baseVm` |
| Target node / pool | `homelab` / `blue-green` |
| OS type | `cloud-init` (Linux, Ubuntu cloud image) |
| CPU | 1 core, 1 socket, `cpu_type = "host"` |
| Memory | 1024 MB (ballooning enabled) |
| Disk | 20 GB on `local-lvm` (`virtio0`) + cloud-init disk (`scsi1`) |
| Network | `virtio` on bridge `vmbr0` |
| IP | `192.168.1.83/24`, gateway `192.168.1.1` |
| DNS | `var.nameserver` (default `8.8.8.8 1.1.1.1`) |
| SSH | Cloud-init `sshkeys` from `var.ssh_keys`; user from `var.ciuser` (default `eric`) |
| Boot | `order=virtio0`, `onboot = true` |
| Guest agent | Enabled (`agent = 1`, `agent_timeout = 200`) |

The resource also enables hotplug for network/disk/USB and adds a serial socket console.

---

## ✅ Task requirement mapping

| Requirement | How this code meets it |
|---|---|
| Use KVM or another hypervisor | Proxmox VE, which runs guests on KVM/QEMU |
| Run a Linux OS | Clones an Ubuntu cloud-init template (`baseVm`, built from the Jammy 22.04 cloud image) |
| Accessible via SSH | SSH public keys are injected through cloud-init and the VM gets a static IP |
| Appropriate resource allocation | 1 vCPU, 1 GB RAM, 20 GB disk; adjust via `cores`/`sockets`, `memory`, and the disk `size` in `devops-vm.tf` |

---

## ⚙️ Configuration

### Variables (`variables.tf`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `pm_api_url` | yes | — | Proxmox API URL, e.g. `https://192.168.1.2:8006/api2/json` |
| `pm_api_token_secret` | yes | — | Proxmox API token secret (marked sensitive) |
| `pm_api_token_id` | yes | — | Proxmox API token ID, e.g. `root@pam!vm-deployer` |
| `ciuser` | no | `eric` | Cloud-init user created on the VM |
| `ssh_keys` | yes | — | List of SSH public keys authorized for `ciuser` |
| `nameserver` | no | `8.8.8.8 1.1.1.1` | Space-separated DNS servers assigned to the VM |
| `START_VMID` | no | `802` | Base VMID; the DevOps VM gets `START_VMID + 7` |
| `devops_vm` | no | `1` | Number of DevOps VMs to create |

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
# devops_vm  = 1
```

Do not commit `terraform.tfvars` or `terraform.tfstate`; both are covered by
`.gitignore`.

---

## 🚀 How to use

1. **Prerequisites on the Proxmox host**
   - Proxmox VE with KVM enabled.
   - A cloud-init-ready Ubuntu template named **`baseVm`**. You can build it with
     `cloudinitVM.sh` (see below) or use an existing template.
   - An Ubuntu cloud image at
     `/var/lib/vz/template/iso/jammy-server-cloudimg-amd64.img`.
   - Storage named `local-lvm`, bridge `vmbr0`, pool `blue-green`, and a node named
     `homelab` (all referenced directly in `devops-vm.tf`).
   - A Proxmox API token with permission to create/clone VMs.
   - A `192.168.1.0/24` network with gateway `192.168.1.1`.

2. **Build the `baseVm` template (optional)**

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
   ssh eric@192.168.1.83
   ```

   The static IP is assigned by cloud-init on first boot, so allow some time for the
   VM to finish booting before connecting.

6. **Destroy**

   ```bash
   terraform destroy
   ```

---

## 🧪 Verification

```bash
terraform validate        # passes locally without contacting Proxmox
terraform state list      # should list only devops_vm[0]
qm list                   # on the Proxmox host
ssh eric@192.168.1.83 'hostnamectl && ip -4 addr'
```

`terraform plan` and `terraform apply` require the Proxmox API to be reachable.

---

## 🛠️ The `cloudinitVM.sh` helper

`cloudinitVM.sh` builds the Proxmox template that Terraform clones. It is **not called
by Terraform**. It:

- Enables `snippets` content on the `dir: local` storage in `/etc/pve/storage.cfg`.
- Writes a minimal cloud-init vendor snippet to `/var/lib/vz/snippets/vendor.yaml`
  (installs `qemu-guest-agent`, `curl`, `nano`, `net-tools` and enables the agent).
- Creates VM **`baseVm`** with VMID **`8000`** from the Jammy (Ubuntu 22.04) cloud
  image, with 1 vCPU, 1024 MB RAM, a 20 GB disk, SeaBIOS/Q35, `virtio` networking on
  `vmbr0`, and a serial console.
- Sets `ciuser`, the cloud-init password (Proxmox hashes it), SSH keys, and DHCP for
  the build phase.
- Boots the VM, waits for the guest agent and cloud-init to finish, cleans the
  cloud-init state and `machine-id`, shuts down, removes the build-time cloud-init
  disk, and converts the VM to a template with `qm template`.

The important values can be overridden with environment variables:

| Variable | Default |
|---|---|
| `VM_ID` | `8000` |
| `VM_NAME` | `baseVm` |
| `STORAGE_POOL` | `local-lvm` |
| `CLOUD_IMAGE` | `/var/lib/vz/template/iso/jammy-server-cloudimg-amd64.img` |
| `CI_USER` | `eric` |
| `CI_PASSWORD` | prompted if not set |
| `SSH_KEYS_FILE` | `$HOME/.ssh/authorized_keys` |
| `DISK_SIZE` | `20G` |
| `VM_MEMORY` | `1024` |
| `VM_CORES` | `1` |
| `BRIDGE` | `vmbr0` |
| `SNIPPETS_STORAGE` | `local` |
| `FORCE` | `0` (set to `1` to replace an existing VMID) |

---

## 📌 Current limitations / notes

- Terraform state is git-ignored and is not committed. If the local state is missing
  but the VM still exists on Proxmox, `terraform apply` will try to create a VM with
  the same VMID and fail. Either restore the previous state file or remove/re-import
  the existing VM before applying.
- Earlier versions of this folder also managed `master` / `worker` VMs. Those entries
  were removed from state; removing an entry from Terraform state does **not** delete
  the VM on Proxmox, so manage or remove them separately.
- The clone source `baseVm` is hard-coded, as are `target_node = "homelab"`,
  `pool = "blue-green"`, `bridge = "vmbr0"`, and `storage = "local-lvm"`.
- Resources are intentionally small (1 vCPU / 1 GB / 20 GB). Increase `cores`,
  `memory`, and the disk `size` if the VM needs to run Docker or monitoring agents.
- The static IP base (`192.168.1.83`) is hard-coded in `devops-vm.tf`; change it
  if it collides with another host.
- `pm_tls_insecure = true` disables TLS verification. This is convenient for a
  homelab but not recommended for production.
- The provider is pinned to the pre-release version `3.0.2-rc04`. After changing the
  provider version, run `terraform init -upgrade` so Terraform downloads the matching
  schema; otherwise an older installed provider can be used and produce errors such as
  `description` / `cpu` not being expected.
- `devops-vm.tf` deliberately uses the older top-level CPU attributes (`cores`,
  `sockets`, `cpu_type`, `numa`) and `desc`. These are accepted by both `3.0.1-rc6`
  and `3.0.2-rc04`; `3.0.2-rc04` only emits deprecation warnings for them. The newer
  `cpu {}` block and `description` attribute do not exist in `3.0.1-rc6`, so using
  them caused schema errors when the older provider was loaded.
- Commit `.terraform.lock.hcl` to keep the provider selection reproducible.
- The template uses Ubuntu 22.04 (Jammy). To use 24.04, set `CLOUD_IMAGE` to a Noble
  cloud image and update the tag in `cloudinitVM.sh`.

---

## 👨‍💻 Author

Originally generated by [@Eric Mwakazi](https://www.linkedin.com/in/eric-mwakazi) and
[@Emmanuel Kirui](https://www.linkedin.com/in/emmanuel-kirui/).
