import subprocess
import unittest
from types import SimpleNamespace

from vice.system_monitor import SystemMonitor


class FakePsutil:
    def __init__(self):
        self.recv = 1_000_000
        self.sent = 500_000

    def cpu_percent(self, interval=None):
        return 23.5

    def virtual_memory(self):
        return SimpleNamespace(total=16 * 1024**3, used=8 * 1024**3, percent=50.0)

    def net_io_counters(self):
        return SimpleNamespace(bytes_recv=self.recv, bytes_sent=self.sent)


class SystemMonitorTests(unittest.TestCase):
    def test_snapshot_reports_cpu_ram_and_nvidia_gpu(self):
        psutil = FakePsutil()
        runner = lambda *args, **kwargs: SimpleNamespace(
            stdout="NVIDIA GeForce RTX 4050 Laptop GPU, 6141, 2048, 37\n",
            returncode=0,
        )
        monitor = SystemMonitor(psutil_module=psutil, command_runner=runner, monotonic=lambda: 10.0)
        result = monitor.snapshot()

        self.assertEqual(result["cpu_percent"], 23.5)
        self.assertEqual(result["ram_percent"], 50.0)
        self.assertAlmostEqual(result["ram_total_gb"], 16.0)
        self.assertEqual(result["gpu_name"], "NVIDIA GeForce RTX 4050 Laptop GPU")
        self.assertEqual(result["gpu_percent"], 37.0)
        self.assertEqual(result["vram_total_mb"], 6141.0)
        self.assertAlmostEqual(result["vram_percent"], 2048 / 6141 * 100)
        self.assertIsNone(result["download_mbps"])

    def test_nvidia_query_uses_subsecond_timeout_for_live_refresh(self):
        captured = {}
        def runner(*args, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                stdout="NVIDIA GPU, 6000, 1000, 20\n",
                returncode=0,
            )
        SystemMonitor(psutil_module=False, command_runner=runner).snapshot()
        self.assertLessEqual(captured["timeout"], 1.0)

    def test_network_rates_are_calculated_from_counter_deltas(self):
        psutil = FakePsutil()
        clock = iter([10.0, 11.0])
        runner = lambda *args, **kwargs: (_ for _ in ()).throw(FileNotFoundError())
        monitor = SystemMonitor(psutil_module=psutil, command_runner=runner, monotonic=lambda: next(clock))
        monitor.snapshot()
        psutil.recv += 1_250_000
        psutil.sent += 250_000
        result = monitor.snapshot()

        self.assertAlmostEqual(result["download_mbps"], 10.0)
        self.assertAlmostEqual(result["upload_mbps"], 2.0)
        self.assertIsNone(result["gpu_percent"])

    def test_missing_psutil_and_gpu_provider_are_reported_without_crashing(self):
        runner = lambda *args, **kwargs: (_ for _ in ()).throw(FileNotFoundError())
        result = SystemMonitor(psutil_module=False, command_runner=runner).snapshot()

        self.assertIsNone(result["cpu_percent"])
        self.assertIsNone(result["ram_percent"])
        self.assertIsNone(result["gpu_percent"])
        self.assertIsNone(result["vram_percent"])
        self.assertIsNone(result["download_mbps"])
        self.assertTrue(result["device_name"])


if __name__ == "__main__":
    unittest.main()
