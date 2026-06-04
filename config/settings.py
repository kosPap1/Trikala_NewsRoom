import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
FINAL_DIR = DATA_DIR / "final"
STATE_DIR = DATA_DIR / "state"
LOOKUP_DIR = DATA_DIR / "lookup"
LOGS_DIR = BASE_DIR / "logs"
REVIEW_DIR = PROCESSED_DIR / "review"
STATIC_DIR = BASE_DIR / "static"

for folder in [DATA_DIR, RAW_DIR, PROCESSED_DIR, FINAL_DIR, STATE_DIR, LOOKUP_DIR, LOGS_DIR, REVIEW_DIR, STATIC_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

SOURCES_YAML = BASE_DIR / "config" / "sources.yaml"
PLACES_GAZETTEER = LOOKUP_DIR / "places_gazetteer.json"
UNKNOWN_PLACES_CSV = LOOKUP_DIR / "unknown_places.csv"

RAW_ARTICLES_CSV = RAW_DIR / "articles_raw.csv"
NORMALIZED_ARTICLES_CSV = PROCESSED_DIR / "articles_normalized.csv"
CLUSTERED_ARTICLES_CSV = PROCESSED_DIR / "articles_clustered.csv"
CANONICAL_ARTICLES_CSV = PROCESSED_DIR / "news_canonical_feed.csv"
RANKED_FEED_CSV = FINAL_DIR / "news_ranked_feed.csv"
CATEGORY_COUNTS_CSV = REVIEW_DIR / "category_counts.csv"
CLASSIFICATION_REVIEW_CSV = REVIEW_DIR / "classification_review.csv"

SCRAPER_STATE_JSON = STATE_DIR / "scraper_state.json"

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_TAGS_URL = f"{OLLAMA_BASE_URL}/api/tags"
OLLAMA_URL = f"{OLLAMA_BASE_URL}/api/generate"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "ilsp/meltemi-instruct-v1.5:latest")
OLLAMA_CONTAINER_NAME = os.getenv("OLLAMA_CONTAINER_NAME", "ollama")
OLLAMA_SUMMARY_TIMEOUT_SECONDS = int(os.getenv("OLLAMA_SUMMARY_TIMEOUT_SECONDS", "120"))
OLLAMA_MAX_TIMEOUTS_PER_RUN = int(os.getenv("OLLAMA_MAX_TIMEOUTS_PER_RUN", "2"))
