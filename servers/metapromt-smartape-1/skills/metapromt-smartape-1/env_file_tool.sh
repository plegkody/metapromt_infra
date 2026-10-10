#!/usr/bin/env bash
#
# env_file_tool — manage a server's .env files WITHOUT ever printing secret VALUES.
# The agent may learn only the LIST OF VARIABLE NAMES; values never leave the file.
#
# Subcommands:
#   keys    <file> [<file> ...]              print variable NAMES only (never values)
#   patch   <patch_file> <target> [...]      merge ONLY the keys present in <patch_file> into targets
#   replace <source_file>  <target> [...]    FULL replace of targets with <source_file> (backup kept)
#
# Environment:
#   RESTART_SERVICES="svc1 svc2"   restart these systemd units after patch/replace
#
# Guarantees for every mutating operation:
#   - a <target>.bak.<YYYYmmdd_HHMMSS> backup is created first;
#   - the target's inode/owner/permissions are preserved (content written in place);
#   - CRLF line endings are stripped (Windows-edited files are safe);
#   - ONLY key names are printed to stdout — values are never echoed.
#
set -euo pipefail

keys_of() {
  grep -E '^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*=' "$1" \
    | sed -E 's/^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)=.*/\1/'
}

cmd_keys() {
  local f
  [ "$#" -ge 1 ] || { echo "keys: need at least one file" >&2; exit 2; }
  for f in "$@"; do
    [ -f "$f" ] || { printf 'not found: %s\n' "$f" >&2; exit 1; }
    printf '%s: ' "$f"; keys_of "$f" | tr '\n' ' '; echo
  done
}

cmd_replace() {
  [ "$#" -ge 2 ] || { echo "replace: need <source_file> <target> [...]" >&2; exit 2; }
  local src="$1"; shift
  [ -f "$src" ] || { printf 'source not found: %s\n' "$src" >&2; exit 1; }
  local t
  for t in "$@"; do
    [ -f "$t" ] || { printf 'target not found: %s\n' "$t" >&2; exit 1; }
    cp -a "$t" "$t.bak.$(date +%Y%m%d_%H%M%S)"
    sed -e 's/\r$//' "$src" > "$t"    # in-place: keeps inode/owner/perms; strips CRLF
    printf 'replaced %s (keys: ' "$t"; keys_of "$t" | tr '\n' ' '; echo ")"
  done
}

cmd_patch() {
  [ "$#" -ge 2 ] || { echo "patch: need <patch_file> <target> [...]" >&2; exit 2; }
  local patch="$1"; shift
  [ -f "$patch" ] || { printf 'patch file not found: %s\n' "$patch" >&2; exit 1; }
  local keys t k tmp
  mapfile -t keys < <(keys_of "$patch")
  [ "${#keys[@]}" -gt 0 ] || { printf 'no KEY= lines in %s\n' "$patch" >&2; exit 1; }
  for t in "$@"; do
    [ -f "$t" ] || { printf 'target not found: %s\n' "$t" >&2; exit 1; }
    tmp="$(mktemp)"; cp -a "$t" "$tmp"
    for k in "${keys[@]}"; do
      PATCH_FILE="$patch" KEY_NAME="$k" TARGET_TMP="$tmp" python3 - <<'PY'
import os
patch = os.environ["PATCH_FILE"]; key = os.environ["KEY_NAME"]; tmp = os.environ["TARGET_TMP"]
value = None
with open(patch, encoding="utf-8") as fh:
    for line in fh:
        if line.startswith(key + "="):
            value = line.rstrip("\r\n").split("=", 1)[1]; break
if value is None:
    raise SystemExit(0)
lines = open(tmp, encoding="utf-8").read().splitlines()
out = []; replaced = False
for ln in lines:
    if ln.startswith(key + "=") and not ln.lstrip().startswith("#"):
        out.append(f"{key}={value}"); replaced = True
    else:
        out.append(ln)
if not replaced:
    out.append(f"{key}={value}")
open(tmp, "w", encoding="utf-8").write("\n".join(out).rstrip("\n") + "\n")
PY
    done
    cp -a "$t" "$t.bak.$(date +%Y%m%d_%H%M%S)"
    cat "$tmp" > "$t"; rm -f "$tmp"
    printf 'patched %s (keys: ' "$t"; printf '%s ' "${keys[@]}"; echo ")"
  done
}

sub="${1:-}"; shift || true
case "$sub" in
  keys)    cmd_keys "$@" ;;
  replace) cmd_replace "$@" ;;
  patch)   cmd_patch "$@" ;;
  *) echo "Usage: $0 {keys|patch|replace} <args>" >&2; exit 2 ;;
esac

if [ -n "${RESTART_SERVICES:-}" ] && { [ "$sub" = "patch" ] || [ "$sub" = "replace" ]; }; then
  printf 'restarting: %s\n' "$RESTART_SERVICES"
  # shellcheck disable=SC2086
  sudo systemctl restart $RESTART_SERVICES
  for svc in $RESTART_SERVICES; do printf '  %s=%s\n' "$svc" "$(systemctl is-active "$svc")"; done
fi
