#!/usr/bin/env bash
# NOTE (2026-11-27): dgutman/presentstan access was revoked on ruvds-de and restored on prod only
# (incident #1594). On ruvds-de it stays revoked. Do not grant access there without an explicit
# operator decision; prod grants are allowed, but review the policy (no root/docker/sudo).
#
# team_access_setup.sh - idempotent provisioning of developer accounts on the
# MetaPromt production server (registry key `metapromt-prod`, host `smartape-1`).
#
# Grants the "developer" tier (see docs/team_access_policy.md):
#   - own user + SSH key (no password, no sudo);
#   - full Docker access via the `docker` group (added 14.10.2026 - the group is
#     root-equivalent and covers BOTH contours, since prod/test share the daemon);
#   - read/write on the code checkouts (/srv/metapromt/repos: prod + test) and on
#     the UI dirs (/var/www/portal*.metapromt.ru) via the `metapromt-dev` group
#     (additive ACLs - the existing owner/group, incl. www-data, are untouched);
#   - read of the env files (secrets) and .deploy.env via the same ACL;
#   - read of logs: supplemental groups `systemd-journal` and `adm`;
#   - a restricted sudo policy: restart the app services, reload nginx, and
#     read-only docker (ps/logs/inspect/stats/compose ps|logs) - nothing else.
#
# The full administrator (plegkody) is NOT changed here.
# Public keys are not secrets; they are copied from the `trendkey` server.
#
# Usage:  sudo bash team_access_setup.sh
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: run as root (sudo bash $0)" >&2
  exit 1
fi

DEV_GROUP="metapromt-dev"
SVC_CTL="$(command -v systemctl || echo /usr/bin/systemctl)"
DOCKER="$(command -v docker || echo /usr/bin/docker)"

declare -A DEV_KEYS
DEV_KEYS[dgutman]="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAID3vuKzlZdtlrmZIx36DExAculeBNQ2utCTV/QtveEhA gluush@gmail.com"
DEV_KEYS[presentstan]="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDdLBgXA6qMJIlgXw0BML4nSxRLBZcTilgmEifLAdv0K presentstan@gmail.com"

echo "[1/6] Group ${DEV_GROUP}..."
getent group "${DEV_GROUP}" >/dev/null || groupadd "${DEV_GROUP}"

echo "[2/6] Users + SSH keys + supplemental groups..."
for u in "${!DEV_KEYS[@]}"; do
  id "${u}" >/dev/null 2>&1 || adduser --disabled-password --gecos "" "${u}"
  install -d -m 700 -o "${u}" -g "${u}" "/home/${u}/.ssh"
  printf '%s\n' "${DEV_KEYS[$u]}" > "/home/${u}/.ssh/authorized_keys"
  chmod 600 "/home/${u}/.ssh/authorized_keys"
  chown "${u}:${u}" "/home/${u}/.ssh/authorized_keys"
  usermod -aG "${DEV_GROUP},systemd-journal,adm,docker" "${u}"
done
# keep the admin able to work with dev-created files through the same group
usermod -aG "${DEV_GROUP}" plegkody || true

echo "[3/6] Packages (acl, postgresql-client)..."
if ! command -v setfacl >/dev/null 2>&1 || ! command -v psql >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq acl postgresql-client
fi

echo "[4/6] Additive ACLs on code + UI dirs (group ${DEV_GROUP}:rwX, default too)..."
for d in /srv/metapromt/repos /var/www/portal.metapromt.ru /var/www/portal.test.metapromt.ru; do
  [[ -e "$d" ]] || continue
  setfacl -R -m "g:${DEV_GROUP}:rwX" "$d"
  find "$d" -type d -print0 | xargs -0 -r setfacl -d -m "g:${DEV_GROUP}:rwX"
  find "$d" -type d -exec chmod g+s {} +
done

echo "[5/6] Restricted sudo policy (/etc/sudoers.d/metapromt-dev)..."
cat > /etc/sudoers.d/metapromt-dev <<EOF
Cmnd_Alias MP_SVC = ${SVC_CTL} restart metapromt-api, ${SVC_CTL} restart metapromt-api-test, ${SVC_CTL} reload nginx
Cmnd_Alias MP_DOCKER_RO = ${DOCKER} ps, ${DOCKER} ps *, ${DOCKER} logs *, ${DOCKER} inspect *, ${DOCKER} stats, ${DOCKER} stats *, ${DOCKER} compose ps *, ${DOCKER} compose logs *
%${DEV_GROUP} ALL=(root) NOPASSWD: MP_SVC, MP_DOCKER_RO
EOF
chmod 440 /etc/sudoers.d/metapromt-dev
visudo -c

echo "[6/6] Result:"
for u in "${!DEV_KEYS[@]}"; do
  echo "--- ${u} ---"
  id "${u}"
  sudo -l -U "${u}" | grep -E "NOPASSWD|may run" || true
done
