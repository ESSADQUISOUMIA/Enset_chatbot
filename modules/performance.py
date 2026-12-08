"""Mesure des performances d'une génération Ollama."""
from dataclasses import asdict, dataclass
from time import perf_counter
from typing import Any, Iterable, Iterator, Optional


@dataclass
class GenerationMetrics:
    response_time_s: Optional[float] = None
    ttft_s: Optional[float] = None
    generated_tokens: Optional[int] = None
    generation_time_s: Optional[float] = None
    tokens_per_second: Optional[float] = None

    def to_dict(self):
        return asdict(self)


def _chunk_value(chunk: Any, name: str):
    if isinstance(chunk, dict):
        return chunk.get(name)
    return getattr(chunk, name, None)


def _chunk_content(chunk: Any) -> str:
    message = _chunk_value(chunk, "message")
    if message is None:
        return ""
    content = _chunk_value(message, "content")
    return content or ""


def measure_stream(chunks: Iterable[Any], metrics: GenerationMetrics) -> Iterator[str]:
    """Yield response text while recording timings and Ollama token stats."""
    started_at = perf_counter()
    first_token_at = None
    generated_tokens = None
    generation_duration_ns = None

    try:
        for chunk in chunks:
            content = _chunk_content(chunk)
            if content:
                if first_token_at is None:
                    first_token_at = perf_counter()
                yield content

            count = _chunk_value(chunk, "eval_count")
            duration = _chunk_value(chunk, "eval_duration")
            if count is not None:
                generated_tokens = count
            if duration is not None:
                generation_duration_ns = duration
    finally:
        finished_at = perf_counter()
        metrics.response_time_s = finished_at - started_at
        if first_token_at is not None:
            metrics.ttft_s = first_token_at - started_at
        if generated_tokens is not None:
            metrics.generated_tokens = generated_tokens
        if generation_duration_ns is not None and generation_duration_ns > 0:
            metrics.generation_time_s = generation_duration_ns / 1_000_000_000
        if metrics.generated_tokens is not None:
            duration_s = metrics.generation_time_s or metrics.response_time_s
            if duration_s and duration_s > 0:
                metrics.tokens_per_second = metrics.generated_tokens / duration_s


def format_metrics(metrics):
    """Format a completed measurement for the Streamlit interface."""
    if isinstance(metrics, GenerationMetrics):
        metrics = metrics.to_dict()

    values = []
    if metrics.get("response_time_s") is not None:
        values.append(f"Temps de réponse : {metrics['response_time_s']:.2f} s")
    if metrics.get("ttft_s") is not None:
        values.append(f"TTFT : {metrics['ttft_s']:.2f} s")
    if metrics.get("generated_tokens") is not None:
        values.append(f"Tokens générés : {metrics['generated_tokens']}")
    if metrics.get("tokens_per_second") is not None:
        values.append(f"Débit : {metrics['tokens_per_second']:.2f} tokens/s")

    hardware = metrics.get("hardware")
    if hardware:
        if hardware.get("cpu_percent_peak") is not None:
            values.append(f"CPU max : {hardware['cpu_percent_peak']:.1f} %")
        if hardware.get("system_ram_used_mb_peak") is not None:
            values.append(
                f"RAM système max : {hardware['system_ram_used_mb_peak']:.0f} / "
                f"{hardware['system_ram_total_mb']:.0f} Mo "
                f"({hardware['system_ram_percent_peak']:.1f} %)"
            )
        if hardware.get("process_ram_mb_peak") is not None:
            values.append(f"RAM chatbot max : {hardware['process_ram_mb_peak']:.0f} Mo")

        gpu_utilization = hardware.get("gpu_utilization_percent_peak")
        gpu_memory_used = hardware.get("gpu_memory_used_mb_peak")
        if gpu_utilization is not None or gpu_memory_used is not None:
            gpu_name = hardware.get("gpu_name") or "GPU"
            gpu_details = [gpu_name]
            if gpu_utilization is not None:
                gpu_details.append(f"{gpu_utilization:.1f} %")
            if gpu_memory_used is not None:
                gpu_memory_total = hardware.get("gpu_memory_total_mb")
                if gpu_memory_total is None:
                    gpu_details.append(f"VRAM {gpu_memory_used:.0f} Mo")
                else:
                    gpu_details.append(
                        f"VRAM {gpu_memory_used:.0f} / {gpu_memory_total:.0f} Mo"
                    )
            values.append("GPU max : " + " — ".join(gpu_details))
        elif hardware.get("gpu_status"):
            values.append(f"GPU : {hardware['gpu_status']}")
        if hardware.get("gpu_status", "").startswith("Erreur"):
            values.append(hardware["gpu_status"])

        if hardware.get("psutil_error"):
            values.append(f"Surveillance CPU/RAM : {hardware['psutil_error']}")
    return " · ".join(values)
