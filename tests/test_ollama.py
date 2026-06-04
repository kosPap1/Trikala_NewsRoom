from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils import ollama


class OllamaStartupTests(unittest.TestCase):
    def test_starts_docker_when_api_is_down(self):
        with (
            mock.patch.object(ollama, "is_ollama_running", side_effect=[False, True]),
            mock.patch.object(ollama, "start_ollama_container", return_value=True) as start,
            mock.patch.object(ollama, "model_available", return_value=True),
            mock.patch.object(ollama, "warmup_model", return_value=True),
        ):
            self.assertTrue(ollama.ensure_ollama_available())
            start.assert_called_once()

    def test_returns_false_when_docker_start_fails(self):
        with (
            mock.patch.object(ollama, "is_ollama_running", return_value=False),
            mock.patch.object(ollama, "start_ollama_container", return_value=False),
            mock.patch.object(ollama, "model_available", return_value=True),
            mock.patch.object(ollama, "warmup_model", return_value=True),
        ):
            self.assertFalse(ollama.ensure_ollama_available())

    def test_returns_false_when_model_is_missing(self):
        with (
            mock.patch.object(ollama, "is_ollama_running", return_value=True),
            mock.patch.object(ollama, "model_available", return_value=False),
            mock.patch.object(ollama, "warmup_model", return_value=True) as warmup,
        ):
            self.assertFalse(ollama.ensure_ollama_available())
            warmup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
