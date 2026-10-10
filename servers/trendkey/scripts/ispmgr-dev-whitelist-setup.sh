#!/bin/sh
# ispmgr-dev-whitelist-setup.sh
#
# Idempotent bootstrap of the developer SSH IP whitelist: creates the two
# ipsets and inserts an ACCEPT rule at the top of the INPUT chain (IPv4 and
# IPv6) so whitelisted source IPs bypass ISPmanager DDoS protection,
# rate-limiting and fail2ban.
#
# Run at boot (after ispmanager-ddos.service) via the systemd unit, or
# manually at any time. Safe to run repeatedly.
set -u

SET4="ispmgr_devs_whitelist"
SET6="ispmgr_devs_whitelist6"
TTL="172800"

ipset -q create "$SET4" hash:ip timeout "$TTL" 2>/dev/null
ipset -q create "$SET6" hash:ip family inet6 timeout "$TTL" 2>/dev/null

iptables -C INPUT -m set --match-set "$SET4" src -j ACCEPT 2>/dev/null || \
    iptables -I INPUT 1 -m set --match-set "$SET4" src -j ACCEPT

ip6tables -C INPUT -m set --match-set "$SET6" src -j ACCEPT 2>/dev/null || \
    ip6tables -I INPUT 1 -m set --match-set "$SET6" src -j ACCEPT

exit 0
