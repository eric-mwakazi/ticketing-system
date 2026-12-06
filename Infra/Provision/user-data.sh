#!/bin/bash
set -euxo pipefail

apt-get update -y
apt-get install -y nginx ufw openssh-server

# # Configure SSH security
# SSHD_CONFIG="/etc/ssh/sshd_config"

# # Disable root login and password authentication
# sed -i \
#   -e 's/^#\?PermitRootLogin.*/PermitRootLogin no/' \
#   -e 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' \
#   -e 's/^#\?PubkeyAuthentication.*/PubkeyAuthentication yes/' \
#   -e 's/^#\?MaxAuthTries.*/MaxAuthTries 3/' \
#   "$SSHD_CONFIG"

# # Validate SSH configuration before proceeding
# sshd -t

# Configure firewall
ufw default deny incoming
ufw default allow outgoing

# Allow SSH and HTTP
ufw allow 22/tcp
ufw allow 80/tcp

# Enable firewall
ufw --force enable

# Create landing page
cat > /var/www/html/index.html <<'EOF'
<!DOCTYPE html>
<html>
<head>
    <title>Ticketing System</title>
</head>
<body>
    <h1>Ticketing System Infrastructure</h1>
    <p>Successfully deployed using Terraform on AWS EC2.</p>
    <p>Web server: Nginx</p>
</body>
</html>
EOF

systemctl enable --now nginx
systemctl restart nginx