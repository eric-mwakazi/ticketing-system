// The resource was previously named `devops-vm-node-01_node`. This block lets an
// existing state file (if restored) keep managing the same VM after the rename
// instead of planning to destroy and recreate it.
moved {
  from = proxmox_vm_qemu.devops-vm-node-01_node
  to   = proxmox_vm_qemu.devops-vm-node-01
}

// Define the Proxmox VM resource
resource "proxmox_vm_qemu" "devops-vm-node-01" {
  count = var.devops-vm-node-01

  name        = "devops-vm-node-0${count.index + 1}"
  desc        = "DevOps utility VM"
  target_node = "homelab"
  pool        = "devops-vm"
  tags        = "blue,green"

  clone   = "baseVm"
  agent   = 1
  os_type = "cloud-init"

  // Cloud-init login settings
  sshkeys    = join("\n", var.ssh_keys)
  ciuser     = var.ciuser
  nameserver = var.nameserver

  // CPU & Memory
  // These top-level attributes are accepted by both 3.0.1-rc6 and 3.0.2-rc04.
  // 3.0.2-rc04 deprecates them in favour of a `cpu {}` block, but that block
  // does not exist in 3.0.1-rc6, so the top-level form keeps the config valid
  // on either provider version.
  cores    = 1
  sockets  = 1
  vcpus    = 0
  cpu_type = "host"
  numa     = false
  memory   = 1024

  // Boot & virtualization settings
  scsihw        = "virtio-scsi-pci"
  boot          = "order=virtio0"
  hotplug       = "network,disk,usb"
  bootdisk      = "virtio0"
  balloon       = 1
  agent_timeout = 200
  vmid          = var.START_VMID + count.index + 7
  onboot        = true

  // Networking
  network {
    id     = 0
    model  = "virtio"
    bridge = "vmbr0"
  }

  # Setup the ip address using cloud-init.
  # Keep in mind to use the CIDR notation for the ip.
  ipconfig0 = "ip=192.168.0.${83 + count.index}/24,gw=192.168.0.1"

  // Cloud-Init Disk
  disk {
    type    = "cloudinit"
    storage = "local-lvm"
    backup  = false
    slot    = "scsi1"
  }

  // Primary Disk
  disk {
    type    = "disk"
    storage = "local-lvm"
    size    = "20G"
    backup  = true
    slot    = "virtio0"
  }

  // Serial Console
  serial {
    id   = 0
    type = "socket"
  }
}
