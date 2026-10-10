#!/bin/sh
# sshd-dev-whitelist.sh
#
# Called by pam_exec (as root) on every SSH session open/close for the sshd
# service. When one of the three key-only developer users opens a session, the
# source IP is added to the developer whitelist ipsets, so ISPmanager DDoS
# protection / rate-limiting and fail2ban never throttle that IP again.
#
# The whitelist entry carries a 48h timeout that is refreshed on every login,
# so a developer who connects regularly stays whitelisted while stale IPs
# (e.g. after a DHCP change) eventually expire.
set -u

SET4="ispmgr_devs_whitelist"
SET6="ispmgr_devs_whitelist6"
TTL="172800"  # 48 hours, refreshed on each login

# Only act on session open (not close), and only for the three dev users.
# These users were created with --disabled-password, so a successful session
# for them is necessarily a public-key login.
[ "${PAM_TYPE:-open_session}" = "open_session" ] || exit 0

case "${PAM_USER:-}" in
    dgutman|plegkody|presentstan) ;;
    *) exit 0 ;;
esac

RHOST="${PAM_RHOST:-}"
[ -n "$RHOST" ] || exit 0

case "$RHOST" in
    *:*)  # IPv6 address
        ipset -q del "$SET6" "$RHOST" 2>/dev/null
        ipset -q add "$SET6" "$RHOST" timeout "$TTL" 2>/dev/null
        ;;
    *.*)  # IPv4 dotted-quad address
        ipset -q del "$SET4" "$RHOST" 2>/dev/null
        ipset -q add "$SET4" "$RHOST" timeout "$TTL" 2>/dev/null
        ;;
esac

exit 0
