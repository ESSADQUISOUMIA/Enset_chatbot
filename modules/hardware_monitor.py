"""Surveillance des ressources système pendant une génération."""
from dataclasses import asdict, dataclass
import shutil
import subprocess
from threading import Event, Thread
from typing import Optional

import psutil


_BYTES_PER_MB = 1024 * 1024


@dataclass
class HardwareMetrics:
    cpu_percent_peak: Optional[float] = None
    system_ram_used_mb_peak: Optional[float] = None
    system_ram_total_mb: Optional[float] = None
    system_ram_percent_peak: Optional[float] = None
    process_ram_mb_peak: Optional[float] = None
    gpu_name: Optional[str] = None
    gpu_utilization_percent_peak: Optional[float] = None
    gpu_memory_used_mb_peak: Optional[float] = None
    gpu_memory_total_mb: Optional[float] = None
    gpu_status: str = "Mesure en attente"
    psutil_error: Optional[str] = None

    def to_dict(self):
        return asdict(self)


class HardwareMonitor:
    """Collecte les pics CPU/RAM et, si possible, ceux du premier GPU NVIDIA."""

    def __init__(self, interval_seconds=0.5):
        if interval_seconds <= 0:
            raise ValueError("L'intervalle de mesure doit être positif.")

        self.interval_seconds = interval_seconds
        self.metrics = HardwareMetrics()
        self._process = psutil.Process()
        self._gpu_executable = shutil.which("nvidia-smi")
        if self._gpu_executable is None:
            self.metrics.gpu_status = "Indisponible (nvidia-smi absent)"
        self._stop_event = Event()
        self._thread = None
        self._started = False

    def start(self):
        if self._started:
            raise RuntimeError("Ce moniteur a déjà été démarré.")
        self._started = True
        self._stop_event.clear()
        psutil.cpu_percent(interval=None)
        self._thread = Thread(target=self._sample_periodically, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        if self._thread is None:
            return self.metrics

        self._stop_event.set()
        self._thread.join()
        self._thread = None
        self._sample()
        if self.metrics.gpu_status == "Mesure en attente":
            self.metrics.gpu_status = "Indisponible (aucune mesure GPU reçue)"
        return self.metrics

    def _sample_periodically(self):
        while not self._stop_event.wait(self.interval_seconds):
            self._sample()

    def _sample(self):
        try:
            cpu_percent = psutil.cpu_percent(interval=None)
            memory = psutil.virtual_memory()
            process_memory = self._process.memory_info().rss / _BYTES_PER_MB
        except psutil.Error as exc:
            self.metrics.psutil_error = str(exc)
        else:
            self.metrics.cpu_percent_peak = _max(self.metrics.cpu_percent_peak, cpu_percent)
            self.metrics.system_ram_used_mb_peak = _max(
                self.metrics.system_ram_used_mb_peak, memory.used / _BYTES_PER_MB
            )
            self.metrics.system_ram_total_mb = memory.total / _BYTES_PER_MB
            self.metrics.system_ram_percent_peak = _max(
                self.metrics.system_ram_percent_peak, memory.percent
            )
            self.metrics.process_ram_mb_peak = _max(
                self.metrics.process_ram_mb_peak, process_memory
            )

        if self._gpu_executable is not None:
            self._sample_gpu()

    def _sample_gpu(self):
        command = [
            self._gpu_executable,
            "--query-gpu=name,utilization.gpu,memory.used,memory.total",
            "--format=csv,noheader,nounits",
            "--id=0",
        ]
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, check=True, timeout=2
            )
            fields = [field.strip() for field in result.stdout.strip().split(",")]
            if len(fields) != 4:
                raise ValueError("Réponse nvidia-smi invalide.")
            name, utilization, memory_used, memory_total = fields
            utilization = float(utilization)
            memory_used = float(memory_used)
            memory_total = float(memory_total)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            self.metrics.gpu_status = f"Erreur nvidia-smi : {exc}"
            self._gpu_executable = None
            return

        self.metrics.gpu_name = name
        self.metrics.gpu_utilization_percent_peak = _max(
            self.metrics.gpu_utilization_percent_peak, utilization
        )
        self.metrics.gpu_memory_used_mb_peak = _max(
            self.metrics.gpu_memory_used_mb_peak, memory_used
        )
        self.metrics.gpu_memory_total_mb = memory_total
        self.metrics.gpu_status = "Disponible (NVIDIA)"


def _max(current, value):
    return value if current is None else max(current, value)
