import unittest

from modules.model_comparison import _build_chart_rows, _build_summary_rows


class ComparisonSummaryTests(unittest.TestCase):
    def test_summary_rows_flatten_performance_and_hardware_metrics(self):
        comparisons = [{
            "created_at": "2026-11-30 00:00:00",
            "question": "Question test",
            "results": [{
                "model": "llama3.2",
                "answer": "Réponse",
                "error": None,
                "metrics": {
                    "response_time_s": 1.234,
                    "ttft_s": 0.456,
                    "generated_tokens": 12,
                    "tokens_per_second": 9.876,
                    "hardware": {
                        "cpu_percent_peak": 45.6,
                        "system_ram_used_mb_peak": 4096,
                        "system_ram_percent_peak": 50.0,
                        "process_ram_mb_peak": 512,
                        "gpu_name": "NVIDIA Test GPU",
                        "gpu_utilization_percent_peak": 60.0,
                        "gpu_memory_used_mb_peak": 1024,
                        "gpu_memory_total_mb": 8192,
                    },
                },
            }],
        }]

        rows = _build_summary_rows(comparisons)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Modèle"], "llama3.2")
        self.assertEqual(rows[0]["Temps réponse (s)"], 1.23)
        self.assertEqual(rows[0]["TTFT (s)"], 0.46)
        self.assertEqual(rows[0]["Tokens générés"], 12)
        self.assertEqual(rows[0]["GPU"], "NVIDIA Test GPU")
        self.assertEqual(rows[0]["VRAM totale (Mo)"], 8192)

    def test_charts_use_available_results_and_label_both_models(self):
        comparison = {
            "results": [
                {"model": "llama3.2", "error": None, "metrics": {"response_time_s": 1.234}},
                {"model": "qwen:0.5b", "error": None, "metrics": {"response_time_s": 0.876}},
                {"model": "broken", "error": "Unavailable", "metrics": {"response_time_s": 0.1}},
            ],
        }

        rows = _build_chart_rows(comparison, "response_time_s", "Temps de réponse (s)")

        self.assertEqual(
            rows,
            [
                {"Modèle": "llama3.2 (A)", "Temps de réponse (s)": 1.23},
                {"Modèle": "qwen:0.5b (B)", "Temps de réponse (s)": 0.88},
            ],
        )

    def test_old_comparisons_without_metrics_remain_summarizable(self):
        rows = _build_summary_rows([{
            "results": [{"model": "old-model", "answer": "Réponse", "error": None}],
        }])

        self.assertEqual(rows[0]["Modèle"], "old-model")
        self.assertIsNone(rows[0]["Temps réponse (s)"])
        self.assertEqual(rows[0]["GPU"], "Non mesuré")


if __name__ == "__main__":
    unittest.main()
