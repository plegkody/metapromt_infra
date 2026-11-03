#!/bin/bash
# Enable HTTP/2 on every HTTPS vhost managed by ISPmanager on the TrendKey host.
#
# Idempotent: a vhost whose TLS listen line already carries `http2` is skipped.
# A timestamped copy of every modified file is kept under
# /etc/nginx/vhosts-backups/ so the change can be rolled back by hand.
#
# NOTE: ISPmanager regenerates /etc/nginx/vhosts/*/*.conf from its templates.
# If the panel rewrites the vhosts (site/SSL changes), re-run this script and
# then check `nginx -t`. See servers/trendkey/docs/nginx-http2.md.
set -euo pipefail

VHOST_GLOB="${1:-/etc/nginx/vhosts/*/*.conf}"
BACKUP_DIR="/etc/nginx/vhosts-backups/http2-$(date +%Y%m%d-%H%M%S)"
MANIFEST="$BACKUP_DIR/manifest.tsv"
changed=0
skipped=0
failed=0

mkdir -p "$BACKUP_DIR"
: > "$MANIFEST"

for conf in $VHOST_GLOB; do
  [ -f "$conf" ] || continue
  if grep -qE '^[[:space:]]*listen[[:space:]]+[^;]*:443[[:space:]]+ssl[[:space:]]*;' "$conf"; then
    backup="$BACKUP_DIR/$(echo "$conf" | tr '/' '_')"
    cp -a "$conf" "$backup"
    printf '%s\t%s\n' "$conf" "$backup" >> "$MANIFEST"
    sed -i -E 's/^([[:space:]]*listen[[:space:]]+[^;]*:443[[:space:]]+ssl)[[:space:]]*;/\1 http2;/' "$conf"
    echo "patched: $conf"
    changed=$((changed + 1))
  else
    skipped=$((skipped + 1))
  fi
done

echo "changed=$changed skipped=$skipped backups=$BACKUP_DIR"

if [ "$changed" -eq 0 ]; then
  echo "nothing to do (HTTP/2 already enabled or no TLS vhosts found)"
  exit 0
fi

if ! nginx -t; then
  echo "nginx -t FAILED — restoring the originals from $BACKUP_DIR" >&2
  while IFS=$'\t' read -r original saved; do
    cp -a "$saved" "$original"
    failed=$((failed + 1))
  done < "$MANIFEST"
  echo "restored $failed file(s); nginx was NOT reloaded" >&2
  exit 1
fi

systemctl reload nginx
echo "nginx reloaded; HTTP/2 enabled on $changed vhost(s)"
