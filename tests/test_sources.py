from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.scraper.sources import load_sources


class SourceLoaderTests(unittest.TestCase):
    def test_loader_includes_all_configured_sources(self):
        sources = load_sources()
        keys = {source["key"] for source in sources}

        self.assertIn("ekalampaka", keys)


if __name__ == "__main__":
    unittest.main()
