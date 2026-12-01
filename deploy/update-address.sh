#!/bin/bash
# Runs on every server start (renthub.service).
# An EC2 instance gets a new public IP after stop/start, so the site address
# (<ip-with-dashes>.sslip.io) changes too: write it to .env, then (re)start
# the containers. Caddy gets an HTTPS certificate for the new name by itself.
set -euo pipefail
APP_DIR="${APP_DIR:-/opt/renthub}"
cd "$APP_DIR"

# Public IP from the EC2 instance metadata service (IMDSv2)
TOKEN=$(curl -sf -X PUT "http://169.254.169.254/latest/api/token" \
  -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
IP=$(curl -sf -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/meta-data/public-ipv4)
SITE="${IP//./-}.sslip.io"

set_env() {  # set_env KEY VALUE: replace the line in .env, or add it
  if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi
}
set_env SITE_ADDRESS "$SITE"
set_env ALLOWED_HOSTS "$SITE"
set_env CSRF_TRUSTED_ORIGINS "https://$SITE"
echo "site address: https://$SITE/"

docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
