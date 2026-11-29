import unittest
from unittest.mock import patch

from modules.conversations import add_message


class ConversationMetricsTests(unittest.TestCase):
    def test_assistant_metrics_are_kept_with_the_message(self):
        conversation = {"title": "Test", "messages": []}
        metrics = {"ttft_s": 0.25, "generated_tokens": 8}

        with patch("modules.conversations.get_current_conversation", return_value=conversation):
            add_message("assistant", "Bonjour", model="llama3.2", metrics=metrics)

        self.assertEqual(conversation["messages"][0]["metrics"], metrics)


if __name__ == "__main__":
    unittest.main()
