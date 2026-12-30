#!/usr/bin/env python3
"""Offline, read-only AutoWheel inventory. No network, sensor I/O or configuration."""

import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys


def read(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip("\0\r\n ")
    except OSError:
        return ""


def run(*args):
    # Restricted search path, with no shell, package downloads or daemon starts.
    try:
        result = subprocess.run(args, timeout=4, capture_output=True, text=True,
                                env={"LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"})
        return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return ""


def packages():
    names = ("docker.io", "docker-ce", "docker-ce-cli", "containerd", "containerd.io",
             "runc", "iptables", "libseccomp2", "libc6", "network-manager", "avahi-daemon",
             "wayvnc", "realvnc-vnc-server", "tigervnc-standalone-server", "openssh-server",
             "raspi-config", "i2c-tools", "python3-smbus", "v4l-utils", "podman")
    lines = run("dpkg-query", "-W", "-f=${Package}\t${db:Status-Status}\t${Version}\\n", *names)
    installed = {}
    for line in lines.splitlines():
        fields = line.split("\t")
        if len(fields) == 3 and fields[0] in names and fields[1] == "installed":
            installed[fields[0]] = fields[2]
    return installed


def devices():
    nodes = {}
    for pattern in ("i2c-[0-9]*", "video[0-9]*", "ttyUSB[0-9]*", "ttyACM[0-9]*"):
        for path in sorted(Path("/dev").glob(pattern)):
            access = "".join(c for c, mode in (("r", os.R_OK), ("w", os.W_OK))
                             if os.access(path, mode))
            nodes[path.name] = access or "no access"
    # Only VID:PID pairs. Never record unique serial numbers, MACs or USB contents.
    usb = []
    for path in Path("/sys/bus/usb/devices").glob("*/idVendor"):
        pair = read(path) + ":" + read(path.with_name("idProduct"))
        if re.fullmatch("[0-9a-f]{4}:[0-9a-f]{4}", pair):
            usb.append(pair)
    return nodes, sorted(usb)


def main():
    if sys.platform != "linux":
        sys.exit("Run on the booted Pi from a terminal, not on the Windows PC.")
    model = read("/proc/device-tree/model")
    is_pi = model.startswith("Raspberry Pi")
    info = platform.freedesktop_os_release()
    nodes, usb = devices()
    root = shutil.disk_usage("/")
    mem = re.search(r"^MemTotal:\s+(\d+)", read("/proc/meminfo"), re.M)
    services = {}
    for name in ("NetworkManager", "avahi-daemon", "ssh", "wayvnc", "vncserver-x11-serviced", "docker"):
        state = run("systemctl", "is-active", name + ".service")
        if state in ("active", "inactive", "failed", "activating", "deactivating"):
            services[name] = state
    flags = run("vcgencmd", "get_throttled") if is_pi else ""
    report = {
        "report": "AutoWheel inventory 1.0 / no motion commands",
        "board": model if is_pi else "Not identified as a Raspberry Pi",
        "os": info.get("PRETTY_NAME"),
        "codename": info.get("VERSION_CODENAME"),
        "userspace": run("dpkg", "--print-architecture") or None,
        "kernel": platform.release(),
        "kernel_arch": platform.machine(),
        "page_bytes": os.sysconf("SC_PAGE_SIZE"),
        "memory_MiB": int(mem[1]) // 1024 if mem else None,
        "root_free_GiB": round(root.free / 2**30, 1),
        "python": platform.python_version(),
        "packages_installed": packages(),
        "system_services": services,
        "ros_local": sorted(p.name for p in Path("/opt/ros").glob("*/")
                            if (p / "setup.bash").is_file()),
        "aw_humble_image_present": Path("/opt/autowheel/humble.sqfs").is_file(),
        "device_permissions": nodes,
        "usb_vid_pid": usb,
        "power_flags": flags if re.fullmatch(r"throttled=0x[0-9a-fA-F]+", flags) else None,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
