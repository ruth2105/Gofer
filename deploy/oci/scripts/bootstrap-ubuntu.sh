#!/usr/bin/env bash
set -Eeuo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run this script with sudo." >&2
    exit 1
fi

if [[ ! -r /etc/os-release ]]; then
    echo "Cannot identify the operating system." >&2
    exit 1
fi

source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
    echo "This bootstrap supports Ubuntu 24.04 only; no changes were made." >&2
    exit 1
fi
if [[ "$(dpkg --print-architecture)" != "arm64" ]]; then
    echo "This bootstrap requires Ubuntu ARM64; no changes were made." >&2
    exit 1
fi

admin_cidr="${ADMIN_SSH_CIDR:-}"
if [[ ! "${admin_cidr}" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}/([0-9]|[12][0-9]|3[0-2])$ ]]; then
    echo "Set ADMIN_SSH_CIDR to the trusted administrator IPv4 CIDR before running." >&2
    exit 1
fi
python3 -c 'import ipaddress,sys; n=ipaddress.ip_network(sys.argv[1], strict=True); sys.exit(0 if isinstance(n, ipaddress.IPv4Network) else 1)' \
    "${admin_cidr}" || {
    echo "ADMIN_SSH_CIDR must be a valid IPv4 CIDR." >&2
    exit 1
}

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get upgrade -y
apt-get install -y ca-certificates curl gnupg

install -d -m 0755 /etc/apt/keyrings
curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key \
    | gpg --dearmor --yes -o /etc/apt/keyrings/nodesource.gpg
chmod 0644 /etc/apt/keyrings/nodesource.gpg
printf 'deb [arch=arm64 signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main\n' \
    > /etc/apt/sources.list.d/nodesource.list

apt-get update
apt-get install -y \
    build-essential \
    certbot \
    git \
    libjpeg-dev \
    libpq-dev \
    nginx \
    nodejs \
    postgresql \
    postgresql-contrib \
    python3-dev \
    python3-venv \
    zlib1g-dev

if ! id gofer >/dev/null 2>&1; then
    useradd --system --create-home --home-dir /srv/gofer --shell /usr/sbin/nologin gofer
fi
install -d -o gofer -g gofer -m 0750 \
    /srv/gofer/app \
    /var/lib/gofer/next-cache
install -d -o gofer -g www-data -m 0750 /var/lib/gofer
install -d -o gofer -g gofer -m 0700 /var/lib/gofer/media
install -d -o gofer -g www-data -m 0750 /var/lib/gofer/staticfiles
install -d -o gofer -g gofer -m 0700 /var/backups/gofer
install -d -o root -g gofer -m 0750 /etc/gofer-scholar

for conf_dir in /etc/postgresql/*/main/conf.d; do
    if [[ -d "${conf_dir}" ]]; then
        printf "listen_addresses = 'localhost'\npassword_encryption = 'scram-sha-256'\n" \
            > "${conf_dir}/99-gofer-local-only.conf"
        chmod 0644 "${conf_dir}/99-gofer-local-only.conf"
    fi
done

systemctl enable --now postgresql
systemctl restart postgresql
if ! runuser -u postgres -- psql -Atqc 'SHOW listen_addresses' | grep -qx localhost; then
    echo "PostgreSQL is not restricted to localhost; stopping before firewall changes." >&2
    exit 1
fi

cat > /etc/ssh/sshd_config.d/99-gofer-hardening.conf <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
X11Forwarding no
MaxAuthTries 3
EOF
sshd -t
systemctl reload ssh

apt-get install -y ufw
ufw default deny incoming
ufw default allow outgoing
ufw allow from "${admin_cidr}" to any port 22 proto tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

systemctl enable --now nginx
printf 'Bootstrap complete. Verify SSH access from the allowed CIDR before disconnecting.\n'
