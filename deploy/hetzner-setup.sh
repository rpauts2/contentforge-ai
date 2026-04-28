#!/usr/bin/env bash
# Hetzner / any Ubuntu-22.04 VPS bootstrap for ContentForge AI.
#
# What this does:
#   1. Installs Docker + Docker Compose plugin + git
#   2. Creates a non-root 'deploy' user with docker group
#   3. Enables the ufw firewall (only 22/80/443 open)
#   4. Clones the repo into /opt/contentforge
#   5. Leaves you to fill in .env and run `docker compose -f docker-compose.prod.yml up -d --build`
#
# Run on a fresh VPS as root:
#   curl -fsSL https://raw.githubusercontent.com/rpauts2/contentforge-ai/main/deploy/hetzner-setup.sh | bash
# Or manually:
#   scp deploy/hetzner-setup.sh root@<ip>:/root/
#   ssh root@<ip> 'bash /root/hetzner-setup.sh'

set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Run this as root (sudo bash $0)." >&2
  exit 1
fi

APP_DIR=/opt/contentforge
REPO_URL="${REPO_URL:-https://github.com/rpauts2/contentforge-ai.git}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"

echo "==> Updating apt + installing base packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y ca-certificates curl gnupg git ufw

echo "==> Installing Docker"
if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
    https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    | tee /etc/apt/sources.list.d/docker.list >/dev/null
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

echo "==> Creating '$DEPLOY_USER' user"
if ! id "$DEPLOY_USER" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$DEPLOY_USER"
fi
usermod -aG docker "$DEPLOY_USER"

echo "==> Configuring firewall (ufw)"
ufw default deny incoming || true
ufw default allow outgoing || true
ufw allow 22/tcp comment 'SSH' || true
ufw allow 80/tcp comment 'HTTP (Traefik ACME)' || true
ufw allow 443/tcp comment 'HTTPS' || true
ufw --force enable

echo "==> Cloning repo to $APP_DIR"
mkdir -p "$APP_DIR"
if [[ -d "$APP_DIR/.git" ]]; then
  git -C "$APP_DIR" pull --ff-only
else
  git clone "$REPO_URL" "$APP_DIR"
fi
chown -R "$DEPLOY_USER:$DEPLOY_USER" "$APP_DIR"

if [[ ! -f "$APP_DIR/.env" ]]; then
  cp "$APP_DIR/.env.prod.example" "$APP_DIR/.env"
  chown "$DEPLOY_USER:$DEPLOY_USER" "$APP_DIR/.env"
  chmod 600 "$APP_DIR/.env"
  echo
  echo "==> A blank .env has been copied from .env.prod.example."
  echo "    Edit $APP_DIR/.env and fill in DOMAIN_APP, DOMAIN_API, ACME_EMAIL,"
  echo "    POSTGRES_PASSWORD, ADMIN_API_TOKEN, and AI/publisher credentials."
fi

cat <<EOF

==============================================================================
  Bootstrap complete.

  Next steps:
    1. Point your DNS A records at this server:
         \$DOMAIN_APP   -> $(curl -s https://ipv4.icanhazip.com || echo "<this-ip>")
         \$DOMAIN_API   -> $(curl -s https://ipv4.icanhazip.com || echo "<this-ip>")
    2. ssh $DEPLOY_USER@<this-ip>
    3. vi $APP_DIR/.env   # fill in values
    4. cd $APP_DIR && docker compose -f docker-compose.prod.yml up -d --build
    5. Watch:      docker compose -f docker-compose.prod.yml logs -f
    6. Update:     cd $APP_DIR && git pull && docker compose -f docker-compose.prod.yml up -d --build

  Traefik will auto-issue Let's Encrypt certificates for both subdomains on
  first request; initial startup may take 30–60 seconds while certs provision.
==============================================================================

EOF
