"""Read-only local Windows/system intelligence for VICE.

No shell commands are used. psutil is installed with the standard VICE setup; standard-library fallbacks remain available.
"""
from __future__ import annotations
import math
import os
import platform
import shutil
import socket
import time
from datetime import datetime, timezone
from pathlib import Path
from . import database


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


def calculate_battery_rate(samples, power_plugged, min_interval_seconds=300, max_interval_seconds=21600):
    """Estimate charge/discharge percent per hour from same-state local samples."""
    if not isinstance(power_plugged, bool) or not isinstance(samples, (list, tuple)) or len(samples) < 2:
        return None
    try:
        current = samples[0]
        current_at = datetime.fromisoformat(str(current["sampled_at"]).replace("Z", "+00:00"))
        current_percent = float(current["percent"])
        if current_at.tzinfo is None or current_at.utcoffset() is None:
            return None
        if not math.isfinite(current_percent) or not 0 <= current_percent <= 100:
            return None
        if bool(current.get("power_plugged")) != power_plugged:
            return None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    for previous in samples[1:]:
        if not isinstance(previous, dict) or bool(previous.get("power_plugged")) != power_plugged:
            continue
        try:
            previous_at = datetime.fromisoformat(str(previous["sampled_at"]).replace("Z", "+00:00"))
            previous_percent = float(previous["percent"])
            if previous_at.tzinfo is None or previous_at.utcoffset() is None or not 0 <= previous_percent <= 100:
                continue
            elapsed = (current_at - previous_at).total_seconds()
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if not min_interval_seconds <= elapsed <= max_interval_seconds:
            continue
        change = current_percent - previous_percent if power_plugged else previous_percent - current_percent
        if change <= 0.2:
            continue
        rate = change / (elapsed / 3600.0)
        if 0.1 <= rate <= 100:
            return rate
    return None


def _battery_rate_text(rate, power_plugged, history_available=True):
    if not history_available:
        return "Rate: unavailable (VICE could not read or store local battery history)"
    if rate is None:
        return "Rate: calculating (VICE samples when you request /battery; check again after at least five minutes)"
    label = "Charge" if power_plugged else "Discharge"
    return f"{label} rate: {rate:.1f}% per hour"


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
    try:
        percent = float(battery.percent)
    except (TypeError, ValueError, OverflowError):
        return "Battery sensor returned an invalid percentage. Rate estimate unavailable."
    if not math.isfinite(percent) or not 0 <= percent <= 100:
        return "Battery sensor returned an invalid percentage. Rate estimate unavailable."
    raw_power_state = getattr(battery, "power_plugged", None)
    if raw_power_state is None:
        remaining = _battery_remaining_text(getattr(battery, "secsleft", None), p)
        return (
            f"Battery: {percent:.0f}%\nPower: unknown\n"
            f"Estimated remaining: {remaining}\n"
            "Rate: unavailable (Windows did not report the power state)"
        )
    power_plugged = bool(raw_power_state)
    state = "charging" if power_plugged else "discharging"
    remaining = _battery_remaining_text(getattr(battery, "secsleft", None), p)
    now = datetime.now(timezone.utc)
    current_sample = {
        "sampled_at": now.isoformat(),
        "percent": percent,
        "power_plugged": power_plugged,
    }
    history_available = False
    try:
        database.record_battery_sample(percent, power_plugged, sampled_at=now)
        history = database.battery_samples(limit=24)
        if history and history[0]["sampled_at"] == current_sample["sampled_at"]:
            history[0] = current_sample
        else:
            history.insert(0, current_sample)
        rate = calculate_battery_rate(history, power_plugged)
        history_available = True
    except Exception:
        rate = None
    rate_text = _battery_rate_text(rate, power_plugged, history_available)
    if not power_plugged and rate and remaining.startswith("unknown"):
        estimate_seconds = int(percent / rate * 3600)
        if 0 < estimate_seconds <= 7 * 24 * 60 * 60:
            remaining = _duration(estimate_seconds) + " (based on local history)"
    return (
        f"Battery: {percent:.0f}%\nPower: {state}\n"
        f"Estimated remaining: {remaining}\n{rate_text}"
    )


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


def gpu_report():
    """Return verified GPU/VRAM telemetry from the existing read-only monitor."""
    try:
        from .system_monitor import SystemMonitor
        snapshot = SystemMonitor().snapshot()
    except Exception as exc:
        return f"GPU report unavailable: {type(exc).__name__}."
    name = snapshot.get("gpu_name")
    if not name:
        return (
            "GPU telemetry is unavailable. VICE could not obtain a supported GPU "
            "provider reading; this does not prove that no GPU is installed."
        )
    lines = ["VICE GPU REPORT", "=" * 16, f"GPU: {name}"]
    utilization = snapshot.get("gpu_percent")
    used = snapshot.get("vram_used_mb")
    total = snapshot.get("vram_total_mb")
    if utilization is None:
        lines.append("GPU utilization: unavailable")
    else:
        lines.append(f"GPU utilization: {float(utilization):.1f}%")
    if used is None or total is None or float(total) <= 0:
        lines.append("VRAM: unavailable")
    else:
        lines.append(
            f"VRAM: {float(used) / 1024:.2f} GB used / "
            f"{float(total) / 1024:.2f} GB total "
            f"({float(snapshot.get('vram_percent') or 0):.1f}% used)"
        )
    lines.append("Source: local read-only hardware telemetry; unsupported values are not guessed.")
    return "\\n".join(lines)
