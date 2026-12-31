#!/bin/bash
# Prepares a new Ubuntu 24.04 server and starts Siyeza on it. Safe to run again.
#
#   sudo bash setup.sh siyeza.example.co.za [control room phone number]
set -euo pipefail

ADDRESS=${1:-}
PHONE=${2:-112}
FOLDER=/opt/siyeza
SOURCE=${SIYEZA_SOURCE:-https://github.com/praise101raspberry/ERDS.git}
BRANCH=${SIYEZA_BRANCH:-main}

say() { printf '\n== %s\n' "$*"; }
fail() { printf '\nSTOPPED: %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || fail "Run this with sudo."
[[ $ADDRESS =~ ^[a-zA-Z0-9]([a-zA-Z0-9.-]*[a-zA-Z0-9])?$ ]] ||
    fail "Give the domain name, for example: sudo bash setup.sh siyeza.example.co.za"
[[ $PHONE =~ ^\+?[0-9\ ]{3,20}$ ]] || fail "The phone number may only have digits."

. /etc/os-release
[[ $ID == ubuntu ]] || fail "This script is made for Ubuntu."

# Without a key for the account in use, turning passwords off would lock you out.
# Keys of other accounts do not count.
account=${SUDO_USER:-root}
keys=$(getent passwd "$account" | cut -d: -f6)/.ssh/authorized_keys
grep -qE '^[^#]*(ssh|ecdsa)-' "$keys" 2>/dev/null ||
    fail "Add your SSH key for $account to this server first. See docs/go-live.md."

if [[ $ADDRESS != localhost ]]; then
    getent ahosts "$ADDRESS" >/dev/null ||
        fail "$ADDRESS does not point anywhere yet. Set its DNS record first."
fi

say "Installing updates and tools"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get upgrade -yq
apt-get install -yq git curl openssl ufw rclone unattended-upgrades

command -v docker >/dev/null || apt-get install -yq docker.io
docker compose version >/dev/null 2>&1 || apt-get install -yq docker-compose-v2
systemctl enable --now docker

say "Turning on automatic security updates"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'APT'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT

# Building needs more memory than a small server has
if [[ -z $(swapon --show) && $(awk '/MemTotal/ {print $2}' /proc/meminfo) -lt 4000000 ]]; then
    say "Adding 2 GB of swap"
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

say "Turning on the firewall"
# Ubuntu only makes this folder at the first login, and sshd needs it to answer
install -d -m 755 /run/sshd

# Whichever port SSH uses here stays open. Without one, stop before locking the door
ssh_ports=$(sshd -T | awk '$1 == "port" {print $2}')
[[ -n $ssh_ports ]] || fail "Could not find the SSH port, so the firewall was not turned on."

for port in $ssh_ports; do
    ufw allow "$port/tcp"
done
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

say "Allowing SSH logins with a key only"
# The first setting found wins, so this file must sort before the others
cat > /etc/ssh/sshd_config.d/00-siyeza.conf <<'SSH'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
SSH
sshd -t
# Ubuntu may only start SSH when somebody connects, and then it reads this anyway
systemctl try-reload-or-restart ssh

say "Downloading Siyeza"
if [[ ! -d $FOLDER/.git ]]; then
    git clone --branch "$BRANCH" "$SOURCE" "$FOLDER"
fi
cd "$FOLDER"
install -d -m 700 backups

if [[ ! -f .env ]]; then
    say "Creating the settings, with new secrets"
    (
        umask 077
        cat > .env <<ENV
SECRET_KEY=$(openssl rand -hex 32)
POSTGRES_PASSWORD=$(openssl rand -hex 24)
ERDS_ADDRESS=$ADDRESS
CONTROL_ROOM_PHONE=$PHONE
OFFSITE_REMOTE=
BACKUP_PING_URL=
ENV
    )
fi

# Said outright and every time, as a server can override the defaults
chmod 600 .env
chmod 700 backups

say "Starting Siyeza. The first time takes several minutes"
docker compose up --build --detach --wait --wait-timeout 600

say "Copying backups to other storage every day"
cat > /etc/systemd/system/siyeza-offsite.service <<UNIT
[Unit]
Description=Copy the Siyeza backups to other storage
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
ExecStart=$FOLDER/scripts/server/offsite.sh
UNIT
cat > /etc/systemd/system/siyeza-offsite.timer <<'UNIT'
[Unit]
Description=Copy the Siyeza backups every day

[Timer]
OnCalendar=daily
RandomizedDelaySec=1h
Persistent=true

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now siyeza-offsite.timer

cat <<DONE

Siyeza is running at https://$ADDRESS

Next, from $FOLDER:
  1. Create the admin account:
       docker compose exec api python -m scripts.create_admin
  2. BEFORE closing this window, open a second one and check you can still log in.
  3. Follow the rest of docs/go-live.md.
DONE
