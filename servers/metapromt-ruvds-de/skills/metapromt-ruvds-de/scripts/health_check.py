#!/usr/bin/env python3
"""
ruvds-de server health check — single self-contained command.

Collects metrics (CPU, memory, disk, swap, docker containers, system services,
firewall/UFW status, ISPmanager firewall conflict, exposed ports, fail2ban)
from the ruvds-de server over SSH and renders a color-coded report.

Usage (from Windows, PowerShell):
    python health_check.py
"""
import base64
import io
import json
import os
import shutil
import subprocess
import sys

# Force UTF-8 output — Windows code page chokes on Unicode otherwise.
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

SSH_ARGS = ["ssh", "-o", "RequestTTY=no", "-o", "RemoteCommand=none", "ruvds-de"]

# Server-side collector: gathers raw metrics and prints a single JSON document.
# It is base64-encoded here and piped to python3 on the server (the only
# reliable way to pass a multi-line script through SSH from PowerShell).
COLLECTOR = r'''
import json, os, shutil, subprocess, time

def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return (r.stdout or "") + (r.stderr or "")

def gb(kb):
    return round(kb / 1024 / 1024, 1)

# uptime + load
up_sec = float(open("/proc/uptime").read().split()[0])
uptime_str = "%dd %dh" % (int(up_sec // 86400), int((up_sec % 86400) // 3600))
load = [round(float(x), 2) for x in open("/proc/loadavg").read().split()[:3]]

# CPU — two samples of /proc/stat, 1s apart
def cpu_sample():
    parts = [int(x) for x in open("/proc/stat").readline().split()[1:]]
    return parts[3] + parts[4], sum(parts)  # idle(+iowait), total
i1, t1 = cpu_sample()
time.sleep(1)
i2, t2 = cpu_sample()
cpu = round((1 - (i2 - i1) / max(1, t2 - t1)) * 100, 1)

# memory / swap
mem = {}
for line in open("/proc/meminfo"):
    k, _, v = line.partition(":")
    mem[k.strip()] = int(v.strip().split()[0])  # kB
mem_total = mem["MemTotal"]
mem_avail = mem.get("MemAvailable", mem["MemFree"])
mem_pct = round((1 - mem_avail / mem_total) * 100, 1)
swap_total = mem.get("SwapTotal", 0)
swap_free = mem.get("SwapFree", 0)
swap_pct = round((1 - swap_free / swap_total) * 100, 1) if swap_total else 0.0

# disk /
d = shutil.disk_usage("/")
disk_pct = round((1 - d.free / d.total) * 100, 1)
disk_total_gb = round(d.total / 1024 / 1024 / 1024, 1)

# docker containers
containers = []
for line in sh("docker ps --format '{{.Names}}|{{.Status}}' 2>/dev/null").splitlines():
    if "|" in line:
        name, _, status = line.partition("|")
        containers.append({"name": name.strip(), "status": status.strip()})

# firewall
ufw_out = sh("ufw status 2>/dev/null")
ufw_status = "active" if "Status: active" in ufw_out else "inactive"
ufw_exposed = []
for line in ufw_out.splitlines():
    ls = line.strip()
    # flag only unscoped (Anywhere / 0.0.0.0/0) allows for sensitive ports;
    # rules limited to a specific IP or docker subnet are legitimate
    if "ALLOW" in ls and ("4000" in ls or "5432" in ls) \
            and ("Anywhere" in ls or "0.0.0.0/0" in ls):
        ufw_exposed.append(ls)

# ISPmanager firewall conflict (panel-managed iptables clashes with UFW)
ispmgr_conflict = "Firewall iptables" in sh(
    "grep -i firewall /usr/local/mgr5/etc/ispmgr.conf 2>/dev/null")

# ISPmanager boot hook: /etc/network/if-up.d/ispmgrfw runs `iptables-restore
# < /etc/ispiptable.conf` on every network-up (boot), which sets INPUT=ACCEPT and
# wipes UFW rules. If this hook is executable again, UFW will be wiped on reboot.
ispmgr_boot_hook_active = os.access("/etc/network/if-up.d/ispmgrfw", os.X_OK)

# sensitive ports listening on a public (non-loopback) interface
listen = sh("ss -tln 2>/dev/null")
public_listening = []
for p in ("4000", "5432"):
    if ("0.0.0.0:" + p in listen) or ("[::]:" + p in listen):
        public_listening.append(p)

# system services
def is_active(svc):
    return "active" if "active" in sh("systemctl is-active " + svc + " 2>/dev/null") else "inactive"
services = {s: is_active(s) for s in ["nginx", "postgresql", "telegram-gateway", "fail2ban"]}

# fail2ban banned count
f2b_banned = 0
for line in sh("fail2ban-client status 2>/dev/null").splitlines():
    if "Currently banned" in line:
        try:
            f2b_banned += int(line.split(":")[-1].strip())
        except ValueError:
            pass

print(json.dumps({
    "hostname": sh("hostname").strip(),
    "uptime": uptime_str,
    "load": load,
    "cpu": cpu,
    "mem": mem_pct,
    "mem_total_gb": gb(mem_total),
    "disk": disk_pct,
    "disk_total_gb": disk_total_gb,
    "swap": swap_pct,
    "ufw_status": ufw_status,
    "ufw_exposed": ufw_exposed,
    "ispmgr_conflict": ispmgr_conflict,
    "ispmgr_boot_hook_active": ispmgr_boot_hook_active,
    "public_listening": public_listening,
    "containers": containers,
    "services": services,
    "fail2ban_banned": f2b_banned,
}))
'''

# ---- rendering ----
RED, GREEN, YELLOW, CYAN, WHITE = 31, 32, 33, 36, 37
BAR_WIDTH = 40


def _color(val, thresholds):
    for lo, hi, code in thresholds:
        if lo <= val < hi:
            return code
    return WHITE


def _bar(label, val, thresholds):
    code = _color(val, thresholds)
    filled = int(val / 100 * BAR_WIDTH)
    bar = "\u2588" * filled + "\u2591" * (BAR_WIDTH - filled)
    print("  {:<10} \033[{}m{}\033[0m {:>6}".format(label, code, bar, "{:.1f}%".format(val)))


def _cont_color(name, status):
    s = status.lower()
    # litellm healthcheck always shows "unhealthy" — rollback-local image lacks curl
    if name.startswith("litellm") and "unhealthy" in s:
        return YELLOW
    if "exited" in s or "restarting" in s or "unhealthy" in s:
        return RED
    if "healthy" in s or s.startswith("up"):
        return GREEN
    return YELLOW


def main():
    b64 = base64.b64encode(COLLECTOR.encode("utf-8")).decode("ascii")
    remote = "echo '{}' | base64 -d | python3".format(b64)
    proc = subprocess.run(SSH_ARGS + [remote], capture_output=True, text=True)
    if proc.returncode != 0 or not proc.stdout.strip():
        print("SSH collection failed:")
        print(proc.stderr or "no output")
        sys.exit(1)

    data = json.loads(proc.stdout)

    w = shutil.get_terminal_size().columns
    print()
    print("=" * min(w, 72))
    print("  ruvds-de ({})  |  Uptime: {}  |  Load: {} {} {}".format(
        data["hostname"], data["uptime"], *data["load"]))
    print("=" * min(w, 72))
    print()

    print("  Resources")
    print("  " + "\u2500" * 60)
    _bar("CPU used", data["cpu"], [(0, 60, GREEN), (60, 85, YELLOW), (85, 101, RED)])
    _bar("Memory", data["mem"], [(0, 60, GREEN), (60, 85, YELLOW), (85, 101, RED)])
    _bar("Disk /", data["disk"], [(0, 50, GREEN), (50, 80, YELLOW), (80, 101, RED)])
    _bar("Swap", data["swap"], [(0, 10, GREEN), (10, 50, YELLOW), (50, 101, RED)])
    print("  (memory total {}G, disk total {}G)".format(data["mem_total_gb"], data["disk_total_gb"]))
    print()

    # Firewall section
    print("  Firewall")
    print("  " + "\u2500" * 60)
    if data["ufw_status"] == "active":
        print("  \033[{}m\u25cf\033[0m UFW: active".format(GREEN))
    else:
        print("  \033[{}m\u25cf\033[0m UFW: INACTIVE — ports exposed to internet!\033[0m".format(RED))
    if data["ispmgr_boot_hook_active"]:
        print("  \033[{}m\u25cf\033[0m ISPmanager boot hook ACTIVE — will wipe UFW on reboot!\033[0m".format(RED))
    else:
        print("  \033[{}m\u25cf\033[0m ISPmanager boot hook disabled (UFW survives reboot)".format(GREEN))
    if data["ispmgr_conflict"]:
        print("  \033[{}m\u25cf\033[0m ispmgr.conf Firewall=iptables (inert while boot hook is off)".format(YELLOW))
    if data["ufw_exposed"]:
        for rule in data["ufw_exposed"]:
            print("  \033[{}m\u25cf\033[0m UFW allows: {}\033[0m".format(RED, rule))
    if data["public_listening"]:
        for p in data["public_listening"]:
            mark = YELLOW if data["ufw_status"] == "active" else RED
            print("  \033[{}m\u25cf\033[0m port {} listens on 0.0.0.0".format(mark, p))
    if (data["ufw_status"] == "active" and not data["ufw_exposed"]
            and not data["ispmgr_boot_hook_active"]):
        print("  \033[{}m\u25cf\033[0m firewall nominal\033[0m".format(GREEN))
    print()

    # Docker containers
    print("  Docker Containers")
    print("  " + "\u2500" * 60)
    for c in data["containers"]:
        sc = _cont_color(c["name"], c["status"])
        print("  \033[{}m\u25cf\033[0m {:<22} {}".format(sc, c["name"], c["status"]))
    if not data["containers"]:
        print("  (none running)")
    print()

    # System services
    print("  System Services")
    print("  " + "\u2500" * 60)
    for svc, state in sorted(data["services"].items()):
        sc = GREEN if state == "active" else RED
        print("  \033[{}m\u25cf\033[0m {:<22} {}".format(sc, svc, state))
    print("  \033[{}m\u25cf\033[0m fail2ban: {} currently banned".format(
        YELLOW if data["fail2ban_banned"] else GREEN, data["fail2ban_banned"]))
    print()

    print("  Legend:  \033[32m\u2588 green (OK)\033[0m  \033[33m\u2588 yellow (warn)\033[0m  "
          "\033[31m\u2588 red (critical)\033[0m")
    print()

    # verdict
    problems = []
    if data["ufw_status"] != "active":
        problems.append("UFW inactive")
    if data["ufw_exposed"]:
        problems.append("port 4000/5432 exposed via UFW rule")
    if data["ispmgr_boot_hook_active"]:
        problems.append("ISPmanager boot hook active — UFW will be wiped on reboot")
    for c in data["containers"]:
        s = c["status"].lower()
        if c["name"].startswith("litellm") and "unhealthy" in s:
            continue  # known false positive (image lacks curl)
        if "unhealthy" in s or "restarting" in s or "exited" in s:
            problems.append("container {} {}".format(c["name"], c["status"]))
    for svc, state in data["services"].items():
        if state != "active":
            problems.append("service {} {}".format(svc, state))
    if data["disk"] >= 80:
        problems.append("disk {}%".format(data["disk"]))
    if data["mem"] >= 85:
        problems.append("memory {}%".format(data["mem"]))

    if problems:
        print("  \033[{}mIssues detected:\033[0m".format(RED))
        for p in problems:
            print("    - " + p)
    else:
        print("  All systems nominal \u2713")
    print()

    sys.stdout.flush()


if __name__ == "__main__":
    main()
