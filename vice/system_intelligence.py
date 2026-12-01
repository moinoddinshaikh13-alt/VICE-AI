"""Read-only local Windows/system intelligence for VICE.

No shell commands are used. psutil is installed with the standard VICE setup; standard-library fallbacks remain available.
"""
from __future__ import annotations
import os
import platform
import shutil
import socket
import time
from pathlib import Path


def _psutil():
    try:
        import psutil
        return psutil
    except ImportError:
        return None


def system_report():
    p = _psutil()
    lines = ["VICE SYSTEM REPORT", "=" * 20,
             f"Computer: {platform.node() or 'Unknown'}",
             f"OS: {platform.system()} {platform.release()} ({platform.version()})",
             f"Architecture: {platform.machine()} / {platform.architecture()[0]}",
             f"Python: {platform.python_version()}",
             f"CPU: {platform.processor() or 'Not reported'}"]
    if p:
        lines += [f"CPU cores: {p.cpu_count(logical=False) or 'Unknown'} physical / {p.cpu_count(logical=True) or 'Unknown'} logical",
                  f"CPU usage: {p.cpu_percent(interval=0.35):.1f}%"]
        vm = p.virtual_memory()
        lines += [f"RAM: {vm.total / 2**30:.2f} GB total; {vm.used / 2**30:.2f} GB used; {vm.available / 2**30:.2f} GB available ({vm.percent:.1f}% used)"]
        boot = p.boot_time()
        lines.append(f"Uptime: {_duration(max(0, time.time() - boot))}")
        try:
            battery = p.sensors_battery()
        except Exception:
            battery = None
        if battery:
            state = "charging" if battery.power_plugged else "on battery"
            lines.append(f"Battery: {battery.percent:.0f}% ({state})")
        else:
            lines.append("Battery: unavailable (desktop or unsupported sensor)")
    else:
        lines += ["Detailed CPU, RAM and uptime metrics are unavailable because the core psutil dependency could not be loaded.",
                  f"Logical CPUs: {os.cpu_count() or 'Unknown'}"]
    lines.append(f"Hostname resolves locally: {'yes' if socket.gethostname() else 'no'}")
    lines.append("Privacy: this report is generated locally and is not sent to the companion.")
    return "\n".join(lines)


def _duration(seconds):
    days, rem = divmod(int(seconds), 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    return f"{days}d {hours}h {minutes}m"


def _volume_key(path):
    """Return a stable key for a mounted volume, including Windows drive roots."""
    try:
        stat = os.stat(path)
        return ("device", stat.st_dev)
    except OSError:
        drive = os.path.splitdrive(os.path.abspath(str(path)))[0]
        if drive:
            return ("drive", drive.casefold())
        return ("path", os.path.normcase(os.path.abspath(str(path))))


def storage_report():
    lines = ["VICE STORAGE REPORT", "=" * 20]
    seen = set()
    candidates = [Path.home(), Path(os.environ.get("SystemDrive", "C:") + "\\")]
    p = _psutil()
    if p:
        try:
            candidates.extend(Path(part.mountpoint) for part in p.disk_partitions(all=False))
        except Exception:
            pass
    for candidate in candidates:
        try:
            if not candidate.exists():
                continue
            key = _volume_key(candidate)
            if key in seen:
                continue
            usage = shutil.disk_usage(candidate)
            seen.add(key)
            lines.append(f"{candidate}: {usage.free / 2**30:.2f} GB free / {usage.total / 2**30:.2f} GB total ({usage.used / usage.total * 100:.1f}% used)")
        except (PermissionError, OSError):
            continue
    return "\n".join(lines)


def process_report(limit=25, sort_by="memory"):
    p = _psutil()
    if not p:
        return "Process inventory is unavailable because the required psutil dependency could not be loaded. Repair the VICE installation to restore it."
    limit = max(1, min(int(limit), 50))
    rows = []
    for proc in p.process_iter(["pid", "name", "cpu_percent", "memory_info", "status"]):
        try:
            info = proc.info
            mem = info.get("memory_info")
            rows.append((float(mem.rss if mem else 0), float(info.get("cpu_percent") or 0),
                         int(info.get("pid") or 0), str(info.get("name") or "Unknown"),
                         str(info.get("status") or "unknown")))
        except (p.NoSuchProcess, p.AccessDenied, p.ZombieProcess):
            continue
    if sort_by == "cpu":
        rows.sort(key=lambda r: r[1], reverse=True)
    else:
        rows.sort(key=lambda r: r[0], reverse=True)
    lines = [f"TOP {limit} PROCESSES (read-only)", "PID       MEMORY MB   CPU %   STATUS      NAME"]
    for memory, cpu, pid, name, status in rows[:limit]:
        lines.append(f"{pid:<9} {memory / 2**20:>9.1f} {cpu:>7.1f}   {status:<10} {name[:50]}")
    lines.append("VICE does not terminate or modify processes from this inventory.")
    return "\n".join(lines)


def _battery_remaining_text(seconds_left, psutil_module):
    """Reject invalid or implausible Windows battery estimates instead of showing nonsense."""
    try:
        seconds = int(seconds_left)
    except (TypeError, ValueError, OverflowError):
        return "unknown (Windows did not provide a reliable estimate)"
    unknown = getattr(psutil_module, "POWER_TIME_UNKNOWN", -1)
    unlimited = getattr(psutil_module, "POWER_TIME_UNLIMITED", -2)
    # A laptop battery estimate beyond seven days is not useful and is commonly
    # a malformed/overflowed Windows power reading.
    if seconds in (unknown, unlimited) or seconds <= 0 or seconds > 7 * 24 * 60 * 60:
        return "unknown (Windows did not provide a reliable estimate)"
    return _duration(seconds)


def battery_report():
    p = _psutil()
    if not p:
        return "Battery details require psutil and a supported battery sensor. This PC may not have a battery."
    try:
        battery = p.sensors_battery()
    except Exception as exc:
        return f"Battery sensor unavailable: {type(exc).__name__}"
    if battery is None:
        return "No battery detected (this is normal on many desktop PCs)."
    state = "charging" if battery.power_plugged else "discharging"
    remaining = _battery_remaining_text(getattr(battery, "secsleft", None), p)
    return f"Battery: {battery.percent:.0f}%\nPower: {state}\nEstimated remaining: {remaining}"


def network_report():
    p = _psutil()
    if not p:
        return "Network adapter details are unavailable because the required psutil dependency could not be loaded. Repair the VICE installation to restore it."
    lines = ["NETWORK ADAPTERS (read-only)"]
    stats = p.net_if_stats()
    for name, item in stats.items():
        lines.append(f"{name}: {'up' if item.isup else 'down'}; speed={item.speed or 'unknown'} Mbps")
    lines.append("VICE reports adapter state only; it does not connect to networks or change settings.")
    return "\n".join(lines)
