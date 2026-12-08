import unittest
from unittest.mock import patch

from modules.performance import GenerationMetrics, format_metrics, measure_stream


class MeasureStreamTests(unittest.TestCase):
    def test_records_ollama_token_stats_and_client_timings(self):
        chunks = [
            {"message": {"content": ""}},
            {"message": {"content": "Bonjour"}},
            {
                "message": {"content": ""},
                "eval_count": 8,
                "eval_duration": 2_000_000_000,
                "done": True,
            },
        ]
        metrics = GenerationMetrics()

        with patch("modules.performance.perf_counter", side_effect=[10.0, 10.25, 11.0]):
            response = "".join(measure_stream(chunks, metrics))

        self.assertEqual(response, "Bonjour")
        self.assertEqual(metrics.response_time_s, 1.0)
        self.assertEqual(metrics.ttft_s, 0.25)
        self.assertEqual(metrics.generated_tokens, 8)
        self.assertEqual(metrics.generation_time_s, 2.0)
        self.assertEqual(metrics.tokens_per_second, 4.0)
        self.assertIn("TTFT : 0.25 s", format_metrics(metrics))

    def test_leaves_token_metrics_unavailable_when_ollama_omits_them(self):
        metrics = GenerationMetrics()

        with patch("modules.performance.perf_counter", side_effect=[1.0, 1.5, 2.0]):
            response = "".join(
                measure_stream([{"message": {"content": "Réponse"}}], metrics)
            )

        self.assertEqual(response, "Réponse")
        self.assertEqual(metrics.response_time_s, 1.0)
        self.assertEqual(metrics.ttft_s, 0.5)
        self.assertIsNone(metrics.generated_tokens)
        self.assertIsNone(metrics.tokens_per_second)

    def test_ttft_is_unavailable_when_no_text_chunk_is_generated(self):
        metrics = GenerationMetrics()

        with patch("modules.performance.perf_counter", side_effect=[3.0, 3.5]):
            response = "".join(
                measure_stream([{"message": {"content": ""}, "done": True}], metrics)
            )

        self.assertEqual(response, "")
        self.assertEqual(metrics.response_time_s, 0.5)
        self.assertIsNone(metrics.ttft_s)


if __name__ == "__main__":
    unittest.main()
