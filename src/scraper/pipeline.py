from __future__ import annotations

import csv
import hashlib
import json
import time
from pathlib import Path

from config.settings import RAW_ARTICLES_CSV, SCRAPER_STATE_JSON
from src.scraper.article_extractor import extract_article_text, extract_date, extract_excerpt
from src.scraper.fetcher import fetch_html, make_session
from src.scraper.parser import extract_candidate_links
from src.scraper.sources import load_sources


RAW_COLUMNS = [
    "fetched_at",
    "site",
    "source_tier",
    "date",
    "category",
    "title",
    "link",
    "excerpt",
    "raw_excerpt",
    "article_text",
    "article_text_len",
    "raw_section",
    "discovered_from",
    "title_hash",
    "is_new",
]


def save_raw_items(items: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RAW_COLUMNS)
        writer.writeheader()

        for item in items:
            row = {col: item.get(col, "") for col in RAW_COLUMNS}
            writer.writerow(row)


def load_state(path: Path) -> dict:
    if not path.exists():
        return {"seen_links": [], "seen_title_hashes": []}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {"seen_links": [], "seen_title_hashes": []}
    return {
        "seen_links": data.get("seen_links", []),
        "seen_title_hashes": data.get("seen_title_hashes", []),
    }


def save_state(path: Path, seen_links: set[str], seen_title_hashes: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "seen_links": sorted(seen_links),
        "seen_title_hashes": sorted(seen_title_hashes),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def make_title_hash(title: str) -> str:
    normalized = " ".join((title or "").lower().split())
    return hashlib.md5(normalized.encode("utf-8")).hexdigest()


def enrich_article(session, item: dict, seen_links: set[str], seen_title_hashes: set[str]) -> dict:
    link = item.get("url", "").strip()
    title = item.get("title", "").strip()
    title_hash = make_title_hash(title)

    row = {
        "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "site": item.get("site", ""),
        "source_tier": item.get("source_tier", ""),
        "date": "",
        "category": item.get("raw_section", ""),
        "title": title,
        "link": link,
        "excerpt": "",
        "raw_excerpt": "",
        "article_text": "",
        "article_text_len": 0,
        "raw_section": item.get("raw_section", ""),
        "discovered_from": item.get("discovered_from", ""),
        "title_hash": title_hash,
        "is_new": link not in seen_links and title_hash not in seen_title_hashes,
    }

    html = fetch_html(session, link)
    if not html:
        return row

    excerpt = extract_excerpt(html)
    article_text = extract_article_text(row["site"], html)

    row["date"] = extract_date(html)
    row["excerpt"] = excerpt
    row["raw_excerpt"] = excerpt
    row["article_text"] = article_text
    row["article_text_len"] = len(article_text)
    return row


def run_homepage_discovery() -> list[dict]:
    sources = load_sources()
    session = make_session()
    state = load_state(SCRAPER_STATE_JSON)
    seen_links = set(state["seen_links"])
    seen_title_hashes = set(state["seen_title_hashes"])

    all_items = []
    seen_urls = set()

    for source in sources:
        source_key = source["key"]
        base_url = source["base_url"]

        print(f"[SOURCE] {source_key} -> {base_url}")

        html = fetch_html(session, base_url)
        if not html:
            print(f"[WARN] Failed to fetch {source_key}")
            continue

        items = extract_candidate_links(html, source)
        print(f"[INFO] {source_key}: extracted {len(items)} items")

        added = 0
        for item in items:
            url = item.get("url", "").strip()
            if not url or url in seen_urls:
                continue

            seen_urls.add(url)
            all_items.append(item)
            added += 1

        print(f"[INFO] {source_key}: added {added} unique items")

    enriched_items = []
    for index, item in enumerate(all_items, start=1):
        print(f"[ARTICLE] {index}/{len(all_items)} {item.get('site', '')}: {item.get('title', '')[:90]}")
        enriched = enrich_article(session, item, seen_links, seen_title_hashes)
        enriched_items.append(enriched)
        if enriched.get("link"):
            seen_links.add(enriched["link"])
        if enriched.get("title_hash"):
            seen_title_hashes.add(enriched["title_hash"])
        time.sleep(0.8)

    save_raw_items(enriched_items, RAW_ARTICLES_CSV)
    save_state(SCRAPER_STATE_JSON, seen_links, seen_title_hashes)
    print(f"[OK] Saved raw items: {RAW_ARTICLES_CSV}")
    print(f"[OK] Total raw items: {len(enriched_items)}")

    return enriched_items
