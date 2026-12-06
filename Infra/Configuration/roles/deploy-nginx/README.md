Deploy Nginx Role
=================
Installs nginx and deploys `templates/nginx/ticketing-system.conf`, which routes `/` to the
frontend container (port 3000) and `/loki/` to Loki (port 3100).

Run it after `deploy-loki`, which creates `/etc/nginx/loki.htpasswd` that the config references.
