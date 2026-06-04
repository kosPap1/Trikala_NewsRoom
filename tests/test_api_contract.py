from __future__ import annotations

import importlib.util
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@unittest.skipIf(importlib.util.find_spec("fastapi") is None, "FastAPI is not installed")
class ApiContractTests(unittest.TestCase):
    def test_load_data_reloads_when_csv_mtime_changes(self):
        from src import api_server

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "news_ranked_feed.csv"
            first = pd.DataFrame(
                [
                    {
                        "rank": 1,
                        "title": "A",
                        "site": "trikalanews",
                        "link": "https://example.test/a",
                        "normalized_category": "other",
                        "location": "trikala",
                        "geo_scope": "local",
                        "story_type": "report",
                        "importance_score": 4.0,
                        "homepage_score": 4.0,
                        "publish_bucket": "main",
                        "cluster_size": 1,
                        "sources_count": 1,
                    }
                ]
            )
            first.to_csv(path, index=False)

            with mock.patch.object(api_server, "RANKED_FEED_CSV", path):
                api_server._cached_df = None
                api_server._last_mtime = None
                self.assertEqual(len(api_server.load_data()), 1)

                time.sleep(0.01)
                second = pd.concat([first, first.assign(rank=2, title="B")], ignore_index=True)
                second.to_csv(path, index=False)

                self.assertEqual(len(api_server.load_data()), 2)


if __name__ == "__main__":
    unittest.main()
