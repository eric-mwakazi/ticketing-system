// Variable definitions
variable "pm_api_url" {
  description = "Proxmox API URL, e.g. https://192.168.0.2:8006/api2/json"
  type        = string
}

variable "pm_api_token_secret" {
  description = "Proxmox API token secret"
  type        = string
  sensitive   = true
}

variable "pm_api_token_id" {
  description = "Proxmox API token ID, e.g. root@pam!vm-deployer"
  type        = string
}

variable "ciuser" {
  description = "The cloud-init user for the VM"
  type        = string
  default     = "eric"
}

variable "ssh_keys" {
  description = "List of SSH public keys to authorize"
  type        = list(string)
}

variable "nameserver" {
  description = "Space-separated DNS servers assigned to the VM"
  type        = string
  default     = "8.8.8.8 1.1.1.1"
}

variable "START_VMID" {
  description = "Base VMID; the DevOps VM uses START_VMID + 7"
  type        = number
  default     = 802
}

variable "devops-vm-node-01" {
  description = "Number of DevOps VMs to create"
  type        = number
  default     = 1
}
