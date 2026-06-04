from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.clustering.dedup import incident_family_key


class DedupTests(unittest.TestCase):
    def test_trikala_family_shooting_incident_family(self):
        first = incident_family_key("Τρίκαλα: Νεκρός ηλικιωμένος από πυροβολισμό", "")
        second = incident_family_key("Νεκρός ο Τρικαλινός που πυροβολήθηκε από τον αδελφό του", "")

        self.assertEqual(first, "trikala_fatal_family_shooting")
        self.assertEqual(second, "trikala_fatal_family_shooting")

    def test_trikala_hospital_mentions_do_not_merge_unrelated_stories(self):
        blood_donation = incident_family_key(
            "Εθελοντική αιμοδοσία από τη ΔΕΕΠ Τρικάλων στις 13 Ιουνίου",
            "Η δράση θα γίνει στο Γενικό Νοσοκομείο Τρικάλων.",
        )
        hospital_cooperation = incident_family_key(
            "Συνεργασία του Δήμου Πύλης με το Γενικό Νοσοκομείο Τρικάλων",
            "Εκπαίδευση πολιτών στις Πρώτες Βοήθειες.",
        )

        self.assertEqual(blood_donation, "")
        self.assertEqual(hospital_cooperation, "")

    def test_prison_search_keeps_specific_family(self):
        family = incident_family_key(
            "Αιφνιδιαστική επιχείρηση παρουσία Εισαγγελέα στις φυλακές Τρικάλων",
            "Έρευνα στις φυλακές Τρικάλων.",
        )

        self.assertEqual(family, "escape_trikala_hospital_prison")


if __name__ == "__main__":
    unittest.main()
