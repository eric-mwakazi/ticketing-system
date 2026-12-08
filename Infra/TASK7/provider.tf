// Define Terraform provider configuration.
// Use the Telmate/proxmox plugin version 3.0.2-rc04.
terraform {
  required_providers {
    proxmox = {
      source  = "Telmate/proxmox"
      version = "3.0.2-rc04"
    }
  }
}


// pm_api_url -> Points to the Proxmox API endpoint (https://<Proxmox-IP>:8006/api2/json).
// pm_api_token_id -> Proxmox API token ID (for example, root@pam!vm-deployer).
// pm_api_token_secret -> The actual API token secret for authentication.
// pm_tls_insecure = true -> Disables SSL verification (not recommended for production).
provider "proxmox" {
  pm_tls_insecure     = true
  pm_api_url          = var.pm_api_url
  pm_api_token_secret = var.pm_api_token_secret
  pm_api_token_id     = var.pm_api_token_id

  // Logging configuration.
  // pm_log_file -> Logs Terraform-Proxmox API interactions to "terraform-plugin-proxmox.log".
  // pm_log_levels:
  //   _default    = "debug" -> Enables debug-level logging.
  //   _capturelog = ""      -> Disables capturing logs separately.
  pm_log_file = "terraform-plugin-proxmox.log"
  pm_log_levels = {
    _default    = "debug"
    _capturelog = ""
  }
}
