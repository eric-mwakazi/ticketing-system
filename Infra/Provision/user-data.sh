
#!/bin/bash
set -euo pipefail

apt-get update -y
apt-get install -y nginx ufw

# Configure firewall
# Change SSH port
sed -i 's/^#Port 22/Port 2368/' /etc/ssh/sshd_config
sed -i 's/^Port 22/Port 2368/' /etc/ssh/sshd_config
# Restart SSH
systemctl restart ssh

# Allow custom SSH port through UFW
ufw allow 2368/tcp
# Allow web port through UFW
ufw default deny incoming
ufw default allow outgoing
ufw allow 'Nginx Full'
# Enable UFW with the configured rules
ufw --force enable

# Custom landing page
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

systemctl enable nginx
systemctl restart nginx
