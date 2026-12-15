#!/usr/bin/env python3
"""FATHER-LINUX-001: read-only local host identification.

Inputs: operating-system APIs and /etc/os-release when present.
Output: JSON report with collected values and per-field limitations.
No subprocess, shell, network, changes, or privileged access.
Scope: introductory inventory, not an autonomous agent or a security audit.
Source: supplied CyberED lesson 1; Flенов, Linux глазами хакера, 6th ed., ch. 1.
Status: prototype; qualification on target systems pending.
"""
import json
import os
import platform
import pwd
import sys
from pathlib import Path


def collect():
    report = {
        "component": "FATHER-LINUX-001",
        "scope": "local_read_only_inventory",
        "system": platform.system(),
        "kernel_release": platform.release(),
        "machine": platform.machine(),
        "user": None,
        "uid": None,
        "groups": [],
        "distribution": {},
        "limitations": [],
    }
    try:
        uid = os.getuid()
        report["uid"] = uid
        report["user"] = pwd.getpwuid(uid).pw_name
    except (AttributeError, KeyError, OSError) as exc:
        report["limitations"].append("user: " + type(exc).__name__)
    try:
        import grp
        primary_gid = os.getgid()
        gids = sorted(set(os.getgroups() + [primary_gid]))
        for gid in gids:
            try:
                name = grp.getgrgid(gid).gr_name
            except KeyError:
                name = None
            report["groups"].append({"gid": gid, "name": name})
    except (AttributeError, OSError, ImportError) as exc:
        report["limitations"].append("groups: " + type(exc).__name__)
    if report["system"] == "Linux":
        try:
            # Python decodes os-release safely without executing shell content.
            report["distribution"] = platform.freedesktop_os_release()
        except (OSError, AttributeError) as exc:
            report["limitations"].append("distribution: " + type(exc).__name__)
    else:
        report["limitations"].append("distribution: Linux os-release not applicable")
    return report


def main():
    if len(sys.argv) != 1:
        print("Usage: python3 linux_inventory.py", file=sys.stderr)
        return 2
    print(json.dumps(collect(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
