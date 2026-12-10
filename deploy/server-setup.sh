#!/bin/bash
# One-shot setup of RentHub on a fresh Ubuntu 24.04 server (AWS EC2).
#
# Use it as EC2 "User data" (runs automatically on first boot), or run it by hand:
#     sudo bash deploy/server-setup.sh
# Safe to run again: steps that are already done are skipped.
#
# What it does: swap, Docker, project from GitHub, .env with random secrets,
# boot service that keeps the site address in sync with the server's public IP,
# hourly timer that expires unanswered booking requests,
# starts the site (HTTPS via Caddy), demo data and an admin user.
# Progress log: /var/log/renthub-setup.log
set -euo pipefail
exec > >(tee -a /var/log/renthub-setup.log) 2>&1
echo "=== RentHub setup started: $(date -u)"

REPO_URL="${REPO_URL:-https://github.com/VadymSlyvkanych/renthub.git}"
BRANCH="${BRANCH:-main}"
APP_DIR="${APP_DIR:-/opt/renthub}"
SEED_DEMO="${SEED_DEMO:-true}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@example.com}"
ADMIN_CREDENTIALS="${ADMIN_CREDENTIALS:-/root/renthub-admin-credentials.txt}"
export DEBIAN_FRONTEND=noninteractive

# 1. Swap: MySQL + Django on a 1 GB server
if ! swapon --show | grep -q /swapfile; then
  echo "--- creating 2 GB swap"
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# 2. Docker Engine + compose plugin from Docker's official repository
if ! command -v docker >/dev/null; then
  echo "--- installing Docker"
  apt-get update -q
  apt-get install -yq ca-certificates curl git openssl unattended-upgrades
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  systemctl enable --now docker
fi
id ubuntu >/dev/null 2>&1 && usermod -aG docker ubuntu

# 3. Project code
if [ ! -d "$APP_DIR/.git" ]; then
  echo "--- cloning $REPO_URL"
  git clone -q --branch "$BRANCH" "$REPO_URL" "$APP_DIR"
else
  echo "--- updating code"
  git -C "$APP_DIR" pull -q
fi
cd "$APP_DIR"

# 4. .env with random secrets (created once, never overwritten)
if [ ! -f .env ]; then
  echo "--- creating .env with random secrets"
  umask 077
  cat > .env <<EOF
SECRET_KEY=$(openssl rand -base64 48 | tr -d '\n/+=')
DEBUG=False
SITE_ADDRESS=
ALLOWED_HOSTS=
CSRF_TRUSTED_ORIGINS=
DB_ENGINE=mysql
DB_NAME=renthub
DB_USER=renthub
DB_PASSWORD=$(openssl rand -hex 16)
DB_ROOT_PASSWORD=$(openssl rand -hex 16)
DB_HOST=db
DB_PORT=3306
JWT_ACCESS_MINUTES=30
JWT_REFRESH_DAYS=7
AUTH_THROTTLE_RATE=10/minute
GUNICORN_WORKERS=2
EOF
  umask 022
fi

# 5. Boot service: on every start, set the address from the current public IP and start the site
echo "--- installing boot service renthub.service"
cat > /etc/systemd/system/renthub.service <<EOF
[Unit]
Description=RentHub: sync site address with the public IP and start containers
After=docker.service network-online.target
Wants=network-online.target
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
Environment=APP_DIR=$APP_DIR
ExecStart=/bin/bash $APP_DIR/deploy/update-address.sh
TimeoutStartSec=900

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable renthub.service
systemctl restart renthub.service   # runs update-address.sh now: address + docker compose up

# 5b. Hourly timer: unanswered booking requests past their deadline -> EXPIRED
echo "--- installing timer renthub-expire.timer"
cat > /etc/systemd/system/renthub-expire.service <<EOF
[Unit]
Description=RentHub: expire unanswered booking requests
After=renthub.service
Requires=renthub.service

[Service]
Type=oneshot
WorkingDirectory=$APP_DIR
ExecStart=/usr/bin/docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T web python manage.py expire_reservations
EOF
cat > /etc/systemd/system/renthub-expire.timer <<EOF
[Unit]
Description=RentHub: expire unanswered booking requests every hour

[Timer]
OnBootSec=5min
OnUnitActiveSec=1h
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now renthub-expire.timer

# 6. Wait until the app has applied its migrations
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
echo "--- waiting for the app"
for _ in $(seq 1 60); do
  if $COMPOSE exec -T web python manage.py migrate --check >/dev/null 2>&1; then break; fi
  sleep 5
done

# 7. Demo data and admin user (only if missing)
if [ "$SEED_DEMO" = "true" ]; then
  $COMPOSE exec -T web python manage.py seed | tail -1
fi
# The password file lives outside the project folder: that folder is the Docker
# build context, and anything in it would be copied into the image.
if [ -f "$APP_DIR/admin-credentials.txt" ] && [ ! -f "$ADMIN_CREDENTIALS" ]; then
  mv "$APP_DIR/admin-credentials.txt" "$ADMIN_CREDENTIALS"   # from older versions of this script
fi
if [ ! -f "$ADMIN_CREDENTIALS" ]; then
  ADMIN_PASSWORD="Adm-$(openssl rand -hex 8)"
  # Only email and password are asked; the username is made from the email.
  if OUTPUT=$($COMPOSE exec -T -e DJANGO_SUPERUSER_PASSWORD="$ADMIN_PASSWORD" web \
      python manage.py createsuperuser --noinput --email "$ADMIN_EMAIL" 2>&1); then
    umask 077
    printf 'Admin: %s\nPassword: %s\n' "$ADMIN_EMAIL" "$ADMIN_PASSWORD" > "$ADMIN_CREDENTIALS"
    umask 022
    echo "--- admin created, credentials in $ADMIN_CREDENTIALS"
  elif echo "$OUTPUT" | grep -qi "already"; then
    echo "--- admin $ADMIN_EMAIL already exists, skipped"
  else
    echo "--- admin NOT created: $OUTPUT"
  fi
fi

echo "=== RentHub is up: https://$(grep '^SITE_ADDRESS=' .env | cut -d= -f2)/   ($(date -u))"
