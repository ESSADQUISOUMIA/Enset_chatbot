import unittest
from types import SimpleNamespace
from unittest.mock import patch

from modules.hardware_monitor import HardwareMonitor
from modules.performance import format_metrics


_MB = 1024 * 1024


class HardwareMonitorTests(unittest.TestCase):
    @patch("modules.hardware_monitor.shutil.which", return_value=None)
    @patch("modules.hardware_monitor.psutil.cpu_percent", return_value=37.5)
    @patch(
        "modules.hardware_monitor.psutil.virtual_memory",
        return_value=SimpleNamespace(used=4 * _MB, total=8 * _MB, percent=50.0),
    )
    @patch("modules.hardware_monitor.psutil.Process")
    def test_records_cpu_and_ram_and_reports_missing_gpu(
        self, process, virtual_memory, cpu_percent, which
    ):
        process.return_value.memory_info.return_value = SimpleNamespace(rss=2 * _MB)
        monitor = HardwareMonitor(interval_seconds=30)

        monitor.start()
        monitor.stop()

        self.assertEqual(monitor.metrics.cpu_percent_peak, 37.5)
        self.assertEqual(monitor.metrics.system_ram_used_mb_peak, 4)
        self.assertEqual(monitor.metrics.system_ram_total_mb, 8)
        self.assertEqual(monitor.metrics.system_ram_percent_peak, 50.0)
        self.assertEqual(monitor.metrics.process_ram_mb_peak, 2)
        self.assertEqual(monitor.metrics.gpu_status, "Indisponible (nvidia-smi absent)")

    @patch("modules.hardware_monitor.shutil.which", return_value="nvidia-smi")
    @patch(
        "modules.hardware_monitor.subprocess.run",
        return_value=SimpleNamespace(stdout="NVIDIA Test GPU, 64, 3072, 8192\n"),
    )
    @patch("modules.hardware_monitor.psutil.cpu_percent", return_value=10.0)
    @patch(
        "modules.hardware_monitor.psutil.virtual_memory",
        return_value=SimpleNamespace(used=1 * _MB, total=8 * _MB, percent=12.5),
    )
    @patch("modules.hardware_monitor.psutil.Process")
    def test_records_nvidia_gpu_utilization_and_memory(
        self, process, virtual_memory, cpu_percent, run, which
    ):
        process.return_value.memory_info.return_value = SimpleNamespace(rss=_MB)
        monitor = HardwareMonitor(interval_seconds=30)

        monitor.start()
        monitor.stop()

        self.assertEqual(monitor.metrics.gpu_name, "NVIDIA Test GPU")
        self.assertEqual(monitor.metrics.gpu_utilization_percent_peak, 64)
        self.assertEqual(monitor.metrics.gpu_memory_used_mb_peak, 3072)
        self.assertEqual(monitor.metrics.gpu_memory_total_mb, 8192)
        self.assertEqual(monitor.metrics.gpu_status, "Disponible (NVIDIA)")
        run.assert_called_once()

    def test_formats_hardware_metrics_for_display(self):
        metrics = {
            "response_time_s": 1.0,
            "hardware": {
                "cpu_percent_peak": 37.5,
                "system_ram_used_mb_peak": 4096,
                "system_ram_total_mb": 8192,
                "system_ram_percent_peak": 50.0,
                "process_ram_mb_peak": 512,
                "gpu_name": None,
                "gpu_utilization_percent_peak": None,
                "gpu_memory_used_mb_peak": None,
                "gpu_memory_total_mb": None,
                "gpu_status": "Indisponible (nvidia-smi absent)",
                "psutil_error": None,
            },
        }

        formatted = format_metrics(metrics)

        self.assertIn("CPU max : 37.5 %", formatted)
        self.assertIn("RAM système max : 4096 / 8192 Mo (50.0 %)", formatted)
        self.assertIn("RAM chatbot max : 512 Mo", formatted)
        self.assertIn("GPU : Indisponible (nvidia-smi absent)", formatted)


if __name__ == "__main__":
    unittest.main()
