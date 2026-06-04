from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.ranking.scorer import is_low_value_story, parse_date


class RankingTests(unittest.TestCase):
    def test_avoid_false_low_value_match_inside_words(self):
        row = pd.Series(
            {
                "normalized_category": "politics",
                "story_type": "report",
                "title": "Να αποφευχθεί η επιδείνωση για τους κτηνοτρόφους",
                "excerpt": "Η Περιφέρεια ζητά λύση για τη μετακίνηση κοπαδιών.",
            }
        )

        self.assertFalse(is_low_value_story(row))

    def test_parse_dot_separated_greek_source_date(self):
        parsed = parse_date("04.06.2026")

        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.year, 2026)
        self.assertEqual(parsed.month, 6)
        self.assertEqual(parsed.day, 4)


if __name__ == "__main__":
    unittest.main()
