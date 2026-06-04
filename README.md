# Trikala News

Conservative hyperlocal news pipeline and FastAPI feed for Trikala, Meteora/Kalampaka, Pyli, Farkadona, and nearby communities.

## Short Description

Trikala News collects articles from curated local sources, extracts and normalizes story data, classifies news conservatively, clusters duplicate coverage, ranks editorially useful stories, and serves the resulting local feed through a FastAPI API and lightweight homepage.

## Features

- YAML-configured local news sources.
- Scraper discovery scans every configured source in `config/sources.yaml`.
- Article extraction with URL normalization, excerpt/body cleanup, dates, and duplicate state.
- Conservative deterministic classification focused on editorial precision.
- Separate category, location, geo-scope, story-type, confidence, and review metadata.
- Gazetteer-first geography for Trikala-region places.
- Duplicate clustering and canonical story selection.
- Ranked CSV feed with legacy-compatible fields.
- Optional Ollama summaries with deterministic fallback when Ollama is unavailable.
- FastAPI endpoints plus a static homepage.

## Data Model

Final feed rows are written to:

```text
data/final/news_ranked_feed.csv
```

Generated CSVs and scraper state are intentionally ignored by Git. The repository keeps only directory placeholders and lookup/config files.

Important final fields include:

```text
rank, link, excerpt, normalized_category, location, geo_scope, story_type,
importance_score, homepage_score, publish_bucket, sources, all_links,
needs_review
```

`normalized_category=local` is intentionally retired. Locality is represented by `location` and `geo_scope`.
Classification review outputs are written under `data/processed/review/` after each run.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Optional local configuration:

```bash
cp .env.example .env
```

## Run

Run the full pipeline, including scraping:

```bash
python run.py pipeline
```

Process existing raw data without scraping:

```bash
python run.py process-existing
```

Equivalent explicit skip-scraper form:

```bash
python run.py pipeline --skip-scraper
```

Start the API and homepage:

```bash
python run.py api --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000/
```

## API Endpoints

- `GET /health`
- `GET /news`
- `GET /news/{rank}`
- `GET /top`
- `GET /categories`
- `GET /locations`
- `GET /sites`
- `GET /feed`
- `GET /feed/homepage`
- `GET /feed/latest`
- `GET /feed/important`
- `GET /feed/trikala`
- `GET /feed/kalampaka`

The API reads `data/final/news_ranked_feed.csv` and reloads it when the CSV changes.

## Ollama

Ollama is optional. When unavailable or too slow, the pipeline uses deterministic fallback summaries and still completes.

Default settings:

```text
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=ilsp/meltemi-instruct-v1.5:latest
OLLAMA_CONTAINER_NAME=ollama
OLLAMA_SUMMARY_TIMEOUT_SECONDS=120
OLLAMA_MAX_TIMEOUTS_PER_RUN=2
```

The pipeline can attempt to start a Docker container named `ollama` when Docker access is available.

## Tests

```bash
python -m unittest discover -s tests
```

## License

This project is licensed under the GNU Affero General Public License v3.0 only. See [LICENSE](LICENSE).

## GitHub Upload

Create an empty repository on GitHub first, then from this directory:

```bash
git init
git add .
git commit -m "Initial Trikala News pipeline and API"
git branch -M main
git remote add origin git@github.com:<your-user>/<your-repo>.git
git push -u origin main
```

Before committing, check what will be included:

```bash
git status --short
git check-ignore -v data/final/news_ranked_feed.csv .venv/bin/python .idea/workspace.xml
```
