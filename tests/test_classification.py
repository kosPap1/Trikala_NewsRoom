from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.analysis.normalizer import classify_category, detect_geo_scope, detect_location, detect_story_type


class ClassificationTests(unittest.TestCase):
    def classify(self, title: str, excerpt: str = "", body: str = "", raw_category: str = "", link: str = ""):
        return classify_category(title, excerpt, body, raw_category, link)

    def test_never_emits_local_category_for_ambiguous_story(self):
        category, source, confidence, needs_review = self.classify("Ωραία ημέρα στα Τρίκαλα")

        self.assertEqual(category, "other")
        self.assertEqual(source, "fallback")
        self.assertEqual(confidence, 0.0)
        self.assertTrue(needs_review)

    def test_obituary_requires_clear_evidence(self):
        category, source, confidence, needs_review = self.classify(
            "Έφυγε από τη ζωή ο Ιωάννης Παπαδόπουλος",
            "Η κηδεία του θα γίνει αύριο στα Τρίκαλα.",
        )

        self.assertEqual(category, "obituaries")
        self.assertEqual(source, "rule")
        self.assertGreaterEqual(confidence, 0.9)
        self.assertFalse(needs_review)

        story_type, is_obituary, is_advertorial = detect_story_type(category, "Έφυγε από τη ζωή", "κηδεία")
        self.assertEqual(story_type, "obituary")
        self.assertTrue(is_obituary)
        self.assertFalse(is_advertorial)

    def test_advertorial_requires_commercial_evidence(self):
        category, _, _, needs_review = self.classify(
            "Ζητείται προσωπικό για εστιατόριο",
            "Νέα θέση εργασίας στα Τρίκαλα.",
        )

        self.assertEqual(category, "advertorial")
        self.assertFalse(needs_review)

    def test_crime_and_accident_are_conservative(self):
        category, _, _, _ = self.classify("Σύλληψη 33χρονου στα Τρίκαλα για ναρκωτικά")
        self.assertEqual(category, "crime")

        category, _, _, _ = self.classify("Τροχαίο ατύχημα με τραυματία στα Τρίκαλα")
        self.assertEqual(category, "accident")

    def test_politics_accepts_strong_title_signal(self):
        category, _, _, needs_review = self.classify("Συνάντηση με τον δήμαρχο")
        self.assertEqual(category, "politics")
        self.assertFalse(needs_review)

        category, _, _, needs_review = self.classify("Δήμος Τρικκαίων: Απόφαση στο δημοτικό συμβούλιο για νέο έργο")
        self.assertEqual(category, "politics")
        self.assertFalse(needs_review)

    def test_classified_ads_are_advertorial(self):
        category, _, _, needs_review = self.classify("Ζητείται receptionist για ξενοδοχείο στην Καλαμπάκα")
        self.assertEqual(category, "advertorial")
        self.assertFalse(needs_review)

    def test_nonlocal_scope_without_location(self):
        scope = detect_geo_scope("Νέα μέτρα στην Αθήνα", "Η κυβέρνηση ανακοίνωσε αλλαγές", "", "unknown")
        self.assertEqual(scope, "national")

        scope = detect_geo_scope("Είδηση στα Τρίκαλα", "", "", "trikala")
        self.assertEqual(scope, "local")

    def test_explicit_foreign_headline_ignores_mismatched_local_body(self):
        stale_body = "Αναστάτωση προκλήθηκε στα Τρίκαλα απέναντι από το ΚΤΕΟ."
        place, area, location, confidence = detect_location(
            "Σκάνδαλο υγείας σε νοσοκομείο στο Πακιστάν",
            "",
            stale_body,
            "farkadonaday",
            {},
        )
        scope = detect_geo_scope(
            "Σκάνδαλο υγείας σε νοσοκομείο στο Πακιστάν",
            "",
            stale_body,
            location,
        )

        self.assertEqual((place, area, location), ("unknown", "unknown", "unknown"))
        self.assertEqual(confidence, 0.0)
        self.assertEqual(scope, "international")


if __name__ == "__main__":
    unittest.main()
