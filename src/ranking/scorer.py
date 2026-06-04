from __future__ import annotations

import math
import re
from datetime import datetime
from typing import Optional

import pandas as pd

from config.settings import CANONICAL_ARTICLES_CSV, RANKED_FEED_CSV
from src.utils.text import normalize_text


CATEGORY_WEIGHTS = {
    "politics": 3.8,
    "crime": 3.5,
    "accident": 3.3,
    "society": 2.8,
    "economy": 2.7,
    "announcements": 1.8,
    "culture": 1.4,
    "sports": 1.3,
    "religion": 0.6,
    "obituaries": -3.0,
    "advertorial": -4.0,
    "other": 0.0,
}

STORY_TYPE_WEIGHTS = {
    "breaking": 3.1,
    "report": 1.3,
    "service": 0.9,
    "event": -0.4,
    "opinion": -0.6,
    "ceremonial": -2.5,
    "obituary": -5.0,
    "advertorial": -6.0,
}

GEO_SCOPE_WEIGHTS = {
    "local": 1.4,
    "unknown": -0.2,
    "national": -1.0,
    "international": -1.6,
}

SITE_WEIGHTS = {
    "trikalanews": 0.35,
    "trikalavoice": 0.25,
    "trikalaerevna": 0.20,
    "trikalaonline": 0.15,
    "trikalaopinion": 0.12,
    "trikalafocus": 0.10,
    "kalabakacity": 0.10,
    "tameteora": 0.10,
    "stagonnews": 0.10,
    "pylinews": 0.10,
    "farkadonaday": 0.10,
    "trikalaola": 0.05,
}

LOCAL_PRIORITY_LOCATIONS = {"trikala", "kalampaka", "pyli", "farkadona", "oichalia"}

HIGH_SIGNAL_TERMS = [
    "τροχαιο",
    "συλληψη",
    "φωτια",
    "πυρκαγια",
    "πλημμυρα",
    "ατυχημα",
    "τραυματ",
    "νεκρ",
    "νοσοκομ",
    "εκλογ",
    "δημοτικο συμβουλιο",
    "περιφερεια",
    "δημος",
    "υπουργ",
    "βουλευτ",
    "εργο",
    "χρηματοδοτ",
    "αναβαθμιση",
    "παρεμβαση",
    "εγκριση",
    "αποφαση",
    "αστυνομ",
    "διακοπη",
]

LOW_SIGNAL_TERMS = [
    "χρονια πολλα",
    "καλη ανασταση",
    "καλο πασχα",
    "πασχαλινο μηνυμα",
    "χαιρετισμος",
]

JUNK_TERMS = [
    "συνταγη",
    "υλικα",
    "εκτελεση",
    "ενοικιαζεται",
    "πωλειται",
    "ζητειται",
    "αγγελια",
]

EVENT_PROMO_TERMS = ["εκδηλωση", "φεστιβαλ", "ημεριδα", "παρουσιαση", "γιορτη", "χορος", "συναυλια"]
LOW_SIGNAL_PATTERNS = [
    r"\bμηνυμα\b",
    r"\bευχες\b",
    r"\bευχεται\b",
    r"\bευχητηριο\b",
    r"\bχρονια πολλα\b",
    r"\bκαλη ανασταση\b",
    r"\bκαλο πασχα\b",
    r"\bπασχαλινο μηνυμα\b",
    r"\bχαιρετισμος\b",
]


def clean_value(value) -> str:
    if pd.isna(value):
        return ""
    return " ".join(str(value).split()).strip()


def parse_date(value: object) -> Optional[datetime]:
    text = clean_value(value)
    if not text:
        return None

    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d/%m/%Y %H:%M:%S",
        "%d.%m.%Y",
        "%d.%m.%Y %H:%M:%S",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text[:19], fmt)
        except Exception:
            pass

    match = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text)
    if match:
        day, month, year = match.groups()
        try:
            return datetime.strptime(f"{day.zfill(2)}/{month.zfill(2)}/{year}", "%d/%m/%Y")
        except Exception:
            pass

    return None


def compute_recency_score(dt: Optional[datetime]) -> float:
    if not dt:
        return 0.0

    hours = max((datetime.now() - dt).total_seconds() / 3600.0, 0.0)
    if hours <= 6:
        return 3.0
    if hours <= 12:
        return 2.4
    if hours <= 24:
        return 1.8
    if hours <= 48:
        return 1.1
    if hours <= 72:
        return 0.6
    return 0.0


def compute_cluster_score(cluster_size: object) -> float:
    try:
        size = max(int(cluster_size), 1)
    except Exception:
        size = 1
    return min(4.0, 1.25 * math.log2(size + 1))


def compute_sources_score(sources_count: object) -> float:
    try:
        count = max(int(sources_count), 1)
    except Exception:
        count = 1
    return min(2.2, 0.8 * math.log2(count + 1))


def text_signal(title: str, excerpt: str) -> float:
    text = normalize_text(f"{title} | {excerpt}")
    score = 0.0
    if any(term in text for term in HIGH_SIGNAL_TERMS):
        score += 1.4
    if any(re.search(pattern, text) for pattern in LOW_SIGNAL_PATTERNS):
        score -= 1.4
    if any(term in text for term in EVENT_PROMO_TERMS):
        score -= 0.8
    if len(title) >= 45:
        score += 0.2
    if len(excerpt) >= 80:
        score += 0.25
    return score


def is_junk_story(title: str, excerpt: str, link: str) -> bool:
    text = normalize_text(f"{title} | {excerpt} | {link}")
    return any(term in text for term in JUNK_TERMS)


def is_low_value_story(row: pd.Series) -> bool:
    category = clean_value(row.get("normalized_category", "")).lower()
    story_type = clean_value(row.get("story_type", "")).lower()
    title = clean_value(row.get("title", ""))
    excerpt = clean_value(row.get("excerpt", ""))
    text = normalize_text(f"{title} | {excerpt}")

    if category in {"obituaries", "advertorial"}:
        return True
    if story_type in {"obituary", "advertorial", "ceremonial"}:
        return True
    return any(re.search(pattern, text) for pattern in LOW_SIGNAL_PATTERNS)


def compute_importance_score(row: pd.Series) -> float:
    title = clean_value(row.get("title", ""))
    excerpt = clean_value(row.get("excerpt", ""))
    site = clean_value(row.get("site", "")).lower()
    category = clean_value(row.get("normalized_category", "other")).lower()
    if category == "local":
        category = "other"
    story_type = clean_value(row.get("story_type", "report")).lower()
    location = clean_value(row.get("location", "unknown")).lower()
    geo_scope = clean_value(row.get("geo_scope", "unknown")).lower()
    category_source = clean_value(row.get("category_source", "")).lower()
    needs_review = bool(row.get("needs_review", False))
    editorial_priority = float(row.get("editorial_priority", 0.0) or 0.0)
    link = clean_value(row.get("link", ""))

    score = 0.0
    score += CATEGORY_WEIGHTS.get(category, 0.0)
    score += STORY_TYPE_WEIGHTS.get(story_type, 0.0)
    score += GEO_SCOPE_WEIGHTS.get(geo_scope, -0.2)
    score += compute_recency_score(row.get("parsed_date"))
    score += compute_cluster_score(row.get("cluster_size", 1))
    score += compute_sources_score(row.get("sources_count", 1))
    score += SITE_WEIGHTS.get(site, 0.0)
    score += text_signal(title, excerpt)

    if location in LOCAL_PRIORITY_LOCATIONS:
        score += 0.8
    if int(row.get("cluster_size", 1) or 1) == 1:
        score -= 0.6
    if is_low_value_story(row):
        score -= 4.0
    if is_junk_story(title, excerpt, link):
        score -= 6.5
    if geo_scope in {"national", "international"} and location == "unknown":
        score -= 2.0
    if category == "other" and needs_review:
        score -= 0.8
    if category_source == "fallback":
        score -= 0.5
    if needs_review:
        score -= 0.25
    if story_type == "event" and int(row.get("sources_count", 1) or 1) == 1:
        score -= 1.2

    score += editorial_priority
    return round(score, 3)


def classify_publish_bucket(row: pd.Series) -> str:
    title = clean_value(row.get("title", ""))
    excerpt = clean_value(row.get("excerpt", ""))
    link = clean_value(row.get("link", ""))
    category = clean_value(row.get("normalized_category", "other")).lower()
    story_type = clean_value(row.get("story_type", "report")).lower()
    homepage_score = float(row.get("homepage_score", 0.0) or 0.0)
    cluster_size = int(row.get("cluster_size", 1) or 1)
    sources_count = int(row.get("sources_count", 1) or 1)
    geo_scope = clean_value(row.get("geo_scope", "unknown")).lower()
    location = clean_value(row.get("location", "unknown")).lower()
    text = normalize_text(f"{title} | {excerpt}")

    if is_junk_story(title, excerpt, link):
        return "drop"
    if category in {"advertorial", "obituaries"} or story_type in {"advertorial", "obituary"}:
        return "drop"
    if story_type == "ceremonial" or is_low_value_story(row):
        return "drop"
    if geo_scope in {"national", "international"} and location == "unknown":
        return "secondary"
    if any(term in text for term in EVENT_PROMO_TERMS) and cluster_size == 1:
        return "secondary"
    if story_type == "event" and sources_count == 1 and homepage_score < 8.8:
        return "secondary"
    if homepage_score >= 10.4 and story_type == "breaking" and category in {"crime", "accident", "politics"}:
        return "hero"
    if homepage_score >= 7.0:
        return "main"
    return "secondary"


def limit_heroes(df: pd.DataFrame, max_heroes: int = 3) -> pd.DataFrame:
    hero_count = 0
    seen_families = set()
    buckets = []

    for _, row in df.iterrows():
        bucket = row["publish_bucket"]
        family = clean_value(row.get("incident_family", ""))
        if bucket == "hero":
            if hero_count >= max_heroes or (family and family in seen_families):
                bucket = "main"
            else:
                hero_count += 1
                if family:
                    seen_families.add(family)
        buckets.append(bucket)

    out = df.copy()
    out["publish_bucket"] = buckets
    return out


def run_ranking() -> pd.DataFrame:
    df = pd.read_csv(CANONICAL_ARTICLES_CSV)

    required = [
        "cluster_id",
        "cluster_size",
        "sources_count",
        "date",
        "site",
        "title",
        "excerpt",
        "link",
        "normalized_category",
        "location",
        "geo_scope",
        "story_type",
        "category_source",
        "low_value_flag",
        "needs_review",
        "editorial_priority",
        "sources",
        "all_links",
        "incident_family",
    ]
    for col in required:
        if col not in df.columns:
            df[col] = ""

    df["normalized_category"] = df["normalized_category"].fillna("other").astype(str).str.lower().replace({"local": "other"})
    df["parsed_date"] = df["date"].apply(parse_date)
    df["importance_score"] = df.apply(compute_importance_score, axis=1)
    df["homepage_score"] = df["importance_score"]
    df["publish_bucket"] = df.apply(classify_publish_bucket, axis=1)

    df = df.sort_values(
        by=["homepage_score", "importance_score", "parsed_date", "cluster_size", "sources_count"],
        ascending=[False, False, False, False, False],
    ).reset_index(drop=True)
    df = limit_heroes(df)

    bucket_order = {"hero": 0, "main": 1, "secondary": 2, "drop": 3}
    df["bucket_order"] = df["publish_bucket"].map(bucket_order).fillna(9)
    df = df.sort_values(
        by=["bucket_order", "homepage_score", "importance_score", "parsed_date", "cluster_size", "sources_count"],
        ascending=[True, False, False, False, False, False],
    ).reset_index(drop=True)
    df["rank"] = range(1, len(df) + 1)

    export_columns = [
        "rank",
        "cluster_id",
        "importance_score",
        "homepage_score",
        "publish_bucket",
        "story_type",
        "category_source",
        "low_value_flag",
        "needs_review",
        "editorial_priority",
        "cluster_size",
        "sources_count",
        "date",
        "parsed_date",
        "normalized_category",
        "location",
        "geo_scope",
        "site",
        "title",
        "excerpt",
        "link",
        "sources",
        "all_links",
    ]
    df["parsed_date"] = df["parsed_date"].apply(lambda value: value.isoformat(timespec="seconds") if pd.notna(value) and value else "")

    RANKED_FEED_CSV.parent.mkdir(parents=True, exist_ok=True)
    df[export_columns].to_csv(RANKED_FEED_CSV, index=False, encoding="utf-8-sig")

    print(f"[OK] Saved ranked feed: {RANKED_FEED_CSV}")
    print(f"[OK] Total ranked stories: {len(df)}")
    print("[OK] Publish buckets:")
    print(df["publish_bucket"].value_counts(dropna=False).to_string())

    return df[export_columns]
