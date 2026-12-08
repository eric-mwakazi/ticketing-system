#!/usr/bin/env bash
#
# Build the Proxmox template "baseVm" that Terraform clones in this folder.
# Run as root on the Proxmox VE host.
#
# The script:
#   1. Enables "snippets" content on the local storage.
#   2. Writes a cloud-init vendor snippet (guest agent and basic tools).
#   3. Creates a VM from the Ubuntu cloud image and lets cloud-init run.
#   4. Cleans cloud-init/machine-id and converts the VM to a template.

set -euo pipefail

# ---------------------------------------------------------------------------
# Configuration (override with environment variables)
# ---------------------------------------------------------------------------
PROXMOX_STORAGE_CFG="${PROXMOX_STORAGE_CFG:-/etc/pve/storage.cfg}"
SNIPPETS_STORAGE="${SNIPPETS_STORAGE:-local}"
SNIPPETS_DIR="${SNIPPETS_DIR:-/var/lib/vz/snippets}"
SNIPPET_FILE="${SNIPPET_FILE:-$SNIPPETS_DIR/vendor.yaml}"
VM_ID="${VM_ID:-8000}"
VM_NAME="${VM_NAME:-baseVm}"
STORAGE_POOL="${STORAGE_POOL:-local-lvm}"
CLOUD_IMAGE="${CLOUD_IMAGE:-/var/lib/vz/template/iso/jammy-server-cloudimg-amd64.img}"
CI_USER="${CI_USER:-eric}"
SSH_KEYS_FILE="${SSH_KEYS_FILE:-$HOME/.ssh/authorized_keys}"
DISK_SIZE="${DISK_SIZE:-20G}"
VM_MEMORY="${VM_MEMORY:-1024}"
VM_CORES="${VM_CORES:-1}"
BRIDGE="${BRIDGE:-vmbr0}"
WORK_IMAGE=""

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
cleanup() { [[ -n "$WORK_IMAGE" && -f "$WORK_IMAGE" ]] && rm -f "$WORK_IMAGE"; }
trap cleanup EXIT

# ---------------------------------------------------------------------------
# Sanity checks
# ---------------------------------------------------------------------------
[[ $EUID -eq 0 ]] || die "run this script as root on the Proxmox VE host"
command -v qm >/dev/null || die "qm not found; is this a Proxmox VE host?"
[[ -f "$CLOUD_IMAGE" ]] || die "cloud image not found: $CLOUD_IMAGE
Download it first, for example:
  wget -O $CLOUD_IMAGE https://cloud-images.ubuntu.com/jammy/current/jammy-server-cloudimg-amd64.img"
[[ -f "$SSH_KEYS_FILE" ]] || die "SSH authorized_keys file not found: $SSH_KEYS_FILE"

if [[ -z "${CI_PASSWORD:-}" ]]; then
  read -rsp "Enter cloud-init password for ${CI_USER}: " CI_PASSWORD
  echo
fi
[[ -n "$CI_PASSWORD" ]] || die "CI_PASSWORD must not be empty"

if qm status "$VM_ID" >/dev/null 2>&1; then
  if [[ "${FORCE:-0}" == "1" ]]; then
    log "FORCE=1: destroying existing VM/CT $VM_ID"
    qm destroy "$VM_ID" --purge
  else
    die "VM/CT $VM_ID already exists. Set FORCE=1 to replace it or choose another VM_ID."
  fi
fi

# ---------------------------------------------------------------------------
# Enable snippets on the storage that holds the vendor snippet
# ---------------------------------------------------------------------------
has_snippets() {
  awk -v st="$SNIPPETS_STORAGE" '
    $1 == "dir:" && $2 == st { inblock = 1; next }
    inblock && /^[^[:space:]]/ { inblock = 0 }
    inblock && $1 == "content" && $0 ~ /(^|,| )snippets(,| |$)/ { found = 1 }
    END { exit found ? 0 : 1 }
  ' "$PROXMOX_STORAGE_CFG"
}

if has_snippets; then
  log "Snippets are already enabled on storage '${SNIPPETS_STORAGE}'."
else
  log "Enabling snippets on storage '${SNIPPETS_STORAGE}' in ${PROXMOX_STORAGE_CFG}..."
  tmp_cfg="$(mktemp)"
  awk -v st="$SNIPPETS_STORAGE" '
    $1 == "dir:" && $2 == st { inblock = 1; print; next }
    inblock && /^[^[:space:]]/ { inblock = 0 }
    inblock && $1 == "content" && !done {
      if ($0 !~ /snippets/) { $0 = $0 ",snippets" }
      done = 1
      print
      next
    }
    { print }
    END {
      if (inblock && !done) { print "    content iso,vztmpl,backup,snippets" }
    }
  ' "$PROXMOX_STORAGE_CFG" > "$tmp_cfg"
  cat "$tmp_cfg" > "$PROXMOX_STORAGE_CFG"
  rm -f "$tmp_cfg"
fi

mkdir -p "$SNIPPETS_DIR"

# ---------------------------------------------------------------------------
# Cloud-init vendor snippet
# ---------------------------------------------------------------------------
# User, password and SSH keys are supplied by Proxmox (qm set
# --ciuser/--cipassword/--sshkeys), so they are not duplicated here.
cat > "$SNIPPET_FILE" <<'EOF'
#cloud-config
package_update: true
packages:
  - qemu-guest-agent
  - curl
  - nano
  - net-tools

runcmd:
  - systemctl enable --now qemu-guest-agent
EOF

log "Wrote cloud-init vendor snippet to ${SNIPPET_FILE}."

# ---------------------------------------------------------------------------
# Prepare a work copy of the cloud image (do not modify the shared image)
# ---------------------------------------------------------------------------
WORK_IMAGE="$(mktemp "/var/tmp/${VM_NAME}-XXXXXX.img")"
cp --sparse=always "$CLOUD_IMAGE" "$WORK_IMAGE"
qemu-img resize "$WORK_IMAGE" "$DISK_SIZE"
log "Prepared ${WORK_IMAGE} resized to ${DISK_SIZE}."

# ---------------------------------------------------------------------------
# Create and provision the VM
# ---------------------------------------------------------------------------
log "Creating VM ${VM_ID} (${VM_NAME})..."
qm create "$VM_ID" \
  --name "$VM_NAME" \
  --ostype l26 \
  --memory "$VM_MEMORY" \
  --agent enabled=1 \
  --bios seabios \
  --machine q35 \
  --cpu host \
  --sockets 1 \
  --cores "$VM_CORES" \
  --vga serial0 \
  --serial0 socket \
  --net0 "virtio,bridge=${BRIDGE}" \
  --scsihw virtio-scsi-pci

log "Importing the cloud image into ${STORAGE_POOL}..."
qm importdisk "$VM_ID" "$WORK_IMAGE" "$STORAGE_POOL"

# Proxmox exposes the imported disk as unused0; attach it as virtio0.
VOLID="$(qm config "$VM_ID" | awk -F': ' '/^unused0:/ {print $2}' | cut -d, -f1)"
[[ -n "$VOLID" ]] || die "could not determine the imported disk volume ID"
qm set "$VM_ID" --virtio0 "${VOLID},discard=on" --boot order=virtio0
qm set "$VM_ID" --scsi1 "${STORAGE_POOL}:cloudinit"

# Proxmox expects the plaintext password here and hashes it itself.
qm set "$VM_ID" \
  --cicustom "vendor=${SNIPPETS_STORAGE}:snippets/$(basename "$SNIPPET_FILE")" \
  --ciuser "$CI_USER" \
  --cipassword "$CI_PASSWORD" \
  --sshkeys "$SSH_KEYS_FILE" \
  --ipconfig0 ip=dhcp

qm set "$VM_ID" --tags "ubuntu-template,22.04,cloudinit" || true

log "Starting VM ${VM_ID} so cloud-init can run..."
qm start "$VM_ID"

# Wait for the QEMU guest agent (installed by cloud-init).
agent_ready=false
for _ in $(seq 1 60); do
  if qm guest exec "$VM_ID" --timeout 5 -- /bin/true >/dev/null 2>&1; then
    agent_ready=true
    break
  fi
  sleep 5
done

if [[ "$agent_ready" == "true" ]]; then
  log "Waiting for cloud-init to finish..."
  qm guest exec "$VM_ID" --timeout 600 -- cloud-init status --wait >/dev/null 2>&1 || true

  log "Cleaning cloud-init state and machine-id..."
  qm guest exec "$VM_ID" --timeout 120 -- cloud-init clean --logs --seed >/dev/null 2>&1 || true
  qm guest exec "$VM_ID" --timeout 120 -- sh -c \
    'truncate -s 0 /etc/machine-id; rm -f /var/lib/dbus/machine-id; ln -s /etc/machine-id /var/lib/dbus/machine-id' \
    >/dev/null 2>&1 || true
else
  log "Guest agent did not become ready; continuing after a short wait."
  sleep 30
fi

log "Shutting down VM ${VM_ID}..."
qm shutdown "$VM_ID" --timeout 120 || true

for _ in $(seq 1 60); do
  [[ "$(qm status "$VM_ID" | awk '{print $2}')" == "stopped" ]] && break
  sleep 2
done
if [[ "$(qm status "$VM_ID" | awk '{print $2}')" != "stopped" ]]; then
  qm stop "$VM_ID"
fi
[[ "$(qm status "$VM_ID" | awk '{print $2}')" == "stopped" ]] || die "VM ${VM_ID} did not stop"

# Remove the build-time cloud-init disk; Terraform creates a fresh one per clone.
qm set "$VM_ID" --delete scsi1 || true

log "Converting VM ${VM_ID} to template..."
qm template "$VM_ID"

log "Done. Template '${VM_NAME}' (VMID ${VM_ID}) is ready for Terraform to clone."
