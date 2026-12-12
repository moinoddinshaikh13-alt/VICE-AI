"""Read-only host hardware and live resource metrics for the VICE desktop UI.

CPU/RAM/network use psutil (a core dependency). NVIDIA GPU/VRAM metrics use
nvidia-smi when available. Unsupported GPU providers are reported as unavailable;
no hardware values are fabricated.
"""
from __future__ import annotations

import csv
import os
import platform
import subprocess
import time


def _load_psutil():
    try:
        import psutil
        return psutil
    except ImportError:
        return None


def _number(value):
    try:
        text = str(value).strip()
        if not text or text.upper() in {"N/A", "[N/A]", "NOT SUPPORTED"}:
            return None
        return float(text)
    except (TypeError, ValueError):
        return None


class SystemMonitor:
    """Collect small, read-only snapshots suitable for periodic UI refreshes."""

    def __init__(self, psutil_module=None, command_runner=None, monotonic=None):
        self._psutil = None if psutil_module is False else (psutil_module or _load_psutil())
        self._run = command_runner or subprocess.run
        self._clock = monotonic or time.monotonic
        self._last_network = None
        self._last_battery_sample_time = None
        self._last_battery_state = None
        if self._psutil is not None:
            try:
                self._psutil.cpu_percent(interval=None)
            except Exception:
                pass

    @staticmethod
    def _device_name():
        if os.name == "nt":
            try:
                import winreg
                with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\BIOS"
                ) as key:
                    manufacturer = str(winreg.QueryValueEx(key, "SystemManufacturer")[0]).strip()
                    product = str(winreg.QueryValueEx(key, "SystemProductName")[0]).strip()
                model = " ".join(part for part in (manufacturer, product) if part)
                if model:
                    return model
            except (ImportError, OSError, ValueError):
                pass
        return platform.node() or "Unknown device"

    @staticmethod
    def _cpu_name():
        name = (platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER", "")).strip()
        if os.name == "nt":
            try:
                import winreg
                with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
                ) as key:
                    name = str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
            except (ImportError, OSError, ValueError):
                pass
        return name or "Not reported by operating system"

    def _gpu_info(self):
        try:
            run_options = {
                "capture_output": True,
                "text": True,
                "timeout": 0.75,
                "check": True,
            }
            if os.name == "nt":
                run_options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            result = self._run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total,memory.used,utilization.gpu",
                    "--format=csv,noheader,nounits",
                ],
                **run_options,
            )
            line = next((line for line in str(result.stdout or "").splitlines() if line.strip()), "")
            if not line:
                return {}
            fields = next(csv.reader([line], skipinitialspace=True))
            if len(fields) < 4:
                return {}
            total_mb = _number(fields[1])
            used_mb = _number(fields[2])
            utilization = _number(fields[3])
            vram_percent = (
                min(100.0, max(0.0, used_mb / total_mb * 100.0))
                if total_mb and used_mb is not None else None
            )
            return {
                "gpu_name": fields[0].strip() or "NVIDIA GPU",
                "gpu_percent": utilization,
                "vram_used_mb": used_mb,
                "vram_total_mb": total_mb,
                "vram_percent": vram_percent,
            }
        except (OSError, subprocess.SubprocessError, StopIteration, csv.Error, ValueError):
            return {}

    def snapshot(self):
        """Return current device identity, CPU/RAM/GPU and network-rate values."""
        p = self._psutil
        result = {
            "device_name": self._device_name(),
            "hostname": platform.node() or "Unknown host",
            "os_name": f"{platform.system()} {platform.release()}".strip(),
            "cpu_name": self._cpu_name(),
            "cpu_cores": os.cpu_count(),
            "cpu_percent": None,
            "ram_used_gb": None,
            "ram_total_gb": None,
            "ram_percent": None,
            "gpu_name": None,
            "gpu_percent": None,
            "vram_used_mb": None,
            "vram_total_mb": None,
            "vram_percent": None,
            "download_mbps": None,
            "upload_mbps": None,
        }

        if p is not None:
            try:
                sample_time = self._clock()
            except Exception:
                sample_time = None
            try:
                result["cpu_percent"] = float(p.cpu_percent(interval=None))
            except Exception:
                pass
            try:
                memory = p.virtual_memory()
                result["ram_used_gb"] = memory.used / (1024 ** 3)
                result["ram_total_gb"] = memory.total / (1024 ** 3)
                result["ram_percent"] = float(memory.percent)
            except Exception:
                pass
            try:
                counters = p.net_io_counters()
                now = sample_time if sample_time is not None else self._clock()
                current = (int(counters.bytes_recv), int(counters.bytes_sent), now)
                if self._last_network is not None:
                    old_recv, old_sent, old_time = self._last_network
                    elapsed = max(0.001, now - old_time)
                    result["download_mbps"] = max(0.0, current[0] - old_recv) * 8 / elapsed / 1_000_000
                    result["upload_mbps"] = max(0.0, current[1] - old_sent) * 8 / elapsed / 1_000_000
                self._last_network = current
            except Exception:
                pass
            try:
                battery_reader = getattr(p, "sensors_battery", None)
                battery = battery_reader() if callable(battery_reader) else None
                percent = float(battery.percent) if battery is not None else None
                power_state = getattr(battery, "power_plugged", None) if battery is not None else None
                if percent is not None and 0 <= percent <= 100 and power_state is not None:
                    plugged = bool(power_state)
                    now = sample_time if sample_time is not None else self._clock()
                    state_changed = (
                        self._last_battery_state is not None
                        and plugged != self._last_battery_state
                    )
                    sample_due = (
                        self._last_battery_sample_time is None
                        or state_changed
                        or now - self._last_battery_sample_time >= 300
                    )
                    if sample_due:
                        result["battery_sample"] = {
                            "percent": percent,
                            "power_plugged": plugged,
                        }
                        self._last_battery_sample_time = now
                        self._last_battery_state = plugged
            except Exception:
                pass

        result.update(self._gpu_info())
        return result
