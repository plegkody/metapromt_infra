#!/usr/bin/env bash
#
# firewall_setup.sh - idempotent UFW policy for the MetaPromt production server
# (registry key `metapromt-prod`, host alias `smartape-1`, serving the prod and
# test contours of metapromt.ru).
#
# Canonical policy (kept in sync with the infra registry servers.yaml under
# `metapromt-prod.firewall` / `metapromt-smartape-1-test.firewall` and documented in
# docs/security.md):
#   - default: deny incoming, allow outgoing;
#   - IPv6: enabled (the same rules apply to both IPv4 and IPv6);
#   - Docker: DEFAULT_FORWARD_POLICY="ACCEPT" (never break container networking
#     - the INPUT policy is what protects the host);
#   - allowed inbound tcp: 22 (rate-limited via `limit`), 80, 443;
#   - enabled at boot.
#
# Safe to run repeatedly: it resets UFW and re-applies the canonical state.
# SSH is allowed BEFORE enabling, so the current session cannot be locked out.
#
# Usage:  sudo bash firewall_setup.sh
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: run as root (sudo bash $0)" >&2
  exit 1
fi

FORWARD_POLICY="ACCEPT"

echo "[1/5] Installing ufw (if missing)..."
if ! command -v ufw >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq ufw
fi

echo "[2/5] Setting /etc/default/ufw (IPV6=yes, DEFAULT_FORWARD_POLICY=${FORWARD_POLICY})..."
sed -i 's/^IPV6=.*/IPV6=yes/' /etc/default/ufw
sed -i "s/^DEFAULT_FORWARD_POLICY=.*/DEFAULT_FORWARD_POLICY=\"${FORWARD_POLICY}\"/" /etc/default/ufw

echo "[3/5] Applying canonical rules..."
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw limit 22/tcp comment 'SSH (rate-limited)'
ufw allow 80/tcp comment 'HTTP (redirect + ACME HTTP-01)'
ufw allow 443/tcp comment 'HTTPS (portal/langfuse/n8n)'

echo "[4/5] Enabling UFW and boot autostart..."
ufw --force enable
systemctl enable ufw

echo "[5/5] Resulting policy:"
ufw status verbose
