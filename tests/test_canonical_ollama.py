from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.clustering import canonical


class CanonicalOllamaTests(unittest.TestCase):
    def test_repeated_timeouts_disable_ollama_for_run(self):
        group = pd.DataFrame(
            [
                {
                    "site": "trikalanews",
                    "title_clean": "Δήμος Τρικκαίων: Νέα παρέμβαση",
                    "excerpt": "Ο Δήμος Τρικκαίων ανακοίνωσε νέα παρέμβαση για την πόλη.",
                    "article_text": "Ο Δήμος Τρικκαίων ανακοίνωσε νέα παρέμβαση για την πόλη. " * 8,
                    "normalized_category": "politics",
                    "story_type": "report",
                    "date": "2026-06-04",
                    "is_advertorial": False,
                    "is_obituary": False,
                    "category_source": "rule",
                },
                {
                    "site": "trikalavoice",
                    "title_clean": "Δήμος Τρικκαίων: Νέα παρέμβαση στην πόλη",
                    "excerpt": "Νέα παρέμβαση ανακοίνωσε ο Δήμος Τρικκαίων.",
                    "article_text": "Νέα παρέμβαση ανακοίνωσε ο Δήμος Τρικκαίων για την πόλη. " * 8,
                    "normalized_category": "politics",
                    "story_type": "report",
                    "date": "2026-06-04",
                    "is_advertorial": False,
                    "is_obituary": False,
                    "category_source": "rule",
                },
            ]
        )

        canonical.OLLAMA_AVAILABLE = True
        canonical.OLLAMA_TIMEOUTS = 0

        with mock.patch.object(canonical, "summarize_with_ollama", side_effect=requests.exceptions.ReadTimeout("slow")):
            first = canonical.build_summary(group)
            second = canonical.build_summary(group)

        self.assertTrue(first)
        self.assertTrue(second)
        self.assertFalse(canonical.OLLAMA_AVAILABLE)
        self.assertEqual(canonical.OLLAMA_TIMEOUTS, canonical.OLLAMA_MAX_TIMEOUTS_PER_RUN)


if __name__ == "__main__":
    unittest.main()
