from __future__ import annotations

from collections import Counter

import pandas as pd
import requests

from config.settings import (
    CANONICAL_ARTICLES_CSV,
    CLUSTERED_ARTICLES_CSV,
    OLLAMA_MAX_TIMEOUTS_PER_RUN,
    OLLAMA_MODEL,
    OLLAMA_SUMMARY_TIMEOUT_SECONDS,
    OLLAMA_URL,
)
from src.utils.ollama import ensure_ollama_available


SOURCE_PRIORITY = {
    "trikalanews": 5,
    "trikalavoice": 4,
    "trikalaerevna": 4,
    "kalabakacity": 4,
    "tameteora": 4,
    "stagonnews": 4,
    "pylinews": 4,
    "farkadonaday": 4,
    "trikalaonline": 3,
    "trikalaola": 3,
    "trikalafocus": 3,
    "trikalaopinion": 2,
}

MAX_SUMMARY_LEN = 420
MIN_SUMMARY_LEN = 45
OLLAMA_AVAILABLE = False
OLLAMA_TIMEOUTS = 0


def clean_value(value) -> str:
    if pd.isna(value):
        return ""
    return " ".join(str(value).split()).strip()


def source_score(site: str) -> int:
    return SOURCE_PRIORITY.get(clean_value(site).lower(), 1)


def score_article(row: pd.Series) -> float:
    score = 0.0
    score += source_score(row.get("site", ""))
    score += min(len(clean_value(row.get("excerpt", ""))) / 60, 3.0)
    score += min(len(clean_value(row.get("article_text", ""))) / 500, 4.0)
    score += min(len(clean_value(row.get("title_clean", ""))) / 50, 2.0)
    if clean_value(row.get("date", "")):
        score += 0.5
    if clean_value(row.get("category_source", "")) == "rule":
        score += 0.4
    if bool(row.get("is_advertorial", False)) or bool(row.get("is_obituary", False)):
        score -= 2.0
    return score


def choose_representative_row(group: pd.DataFrame) -> pd.Series:
    scored = group.copy()
    scored["representative_score"] = scored.apply(score_article, axis=1)
    scored = scored.sort_values(
        by=["representative_score", "site", "title_clean"],
        ascending=[False, True, True],
    )
    return scored.iloc[0]


def weighted_consensus(group: pd.DataFrame, column: str, default: str = "") -> str:
    if column not in group.columns:
        return default

    votes: dict[str, float] = {}
    for _, row in group.iterrows():
        value = clean_value(row.get(column, ""))
        if not value:
            continue
        votes[value] = votes.get(value, 0.0) + score_article(row)

    if not votes:
        return default
    return max(votes.items(), key=lambda item: item[1])[0]


def consensus_bool(group: pd.DataFrame, column: str) -> bool:
    if column not in group.columns:
        return False
    return bool(group[column].fillna(False).astype(bool).any())


def collect_unique(group: pd.DataFrame, column: str, separator: str = ", ") -> str:
    values = []
    seen = set()
    if column not in group.columns:
        return ""
    for raw in group[column].fillna("").astype(str):
        value = clean_value(raw)
        if value and value not in seen:
            seen.add(value)
            values.append(value)
    return separator.join(values)


def split_sentences(text: str) -> list[str]:
    sentences = []
    for chunk in text.replace("!", ".").replace(";", ".").split("."):
        sentence = clean_value(chunk)
        if sentence:
            sentences.append(sentence)
    return sentences


def build_fallback_summary(group: pd.DataFrame) -> str:
    ranked = group.copy()
    ranked["representative_score"] = ranked.apply(score_article, axis=1)
    ranked = ranked.sort_values("representative_score", ascending=False)

    for _, row in ranked.iterrows():
        excerpt = clean_value(row.get("excerpt", ""))
        article_text = clean_value(row.get("article_text", ""))
        title = clean_value(row.get("title_clean", "") or row.get("title", ""))

        source_text = excerpt if len(excerpt) >= MIN_SUMMARY_LEN else article_text
        sentences = [s for s in split_sentences(source_text) if len(s) >= 35]
        if sentences:
            out = ". ".join(sentences[:2]).strip(" .")
            if len(out) > MAX_SUMMARY_LEN:
                out = out[:MAX_SUMMARY_LEN].rstrip(" ,;:-")
            return out + "."

        if len(source_text) >= MIN_SUMMARY_LEN:
            out = source_text[:MAX_SUMMARY_LEN].rstrip(" ,;:-")
            return out + ("..." if len(source_text) > MAX_SUMMARY_LEN else "")

        if title:
            return title

    return ""


def should_use_ollama(group: pd.DataFrame) -> bool:
    if len(group) <= 1:
        return False
    category = weighted_consensus(group, "normalized_category", "other")
    story_type = weighted_consensus(group, "story_type", "report")
    if category in {"obituaries", "advertorial"} or story_type in {"obituary", "advertorial", "ceremonial"}:
        return False
    return any(len(clean_value(text)) >= 180 for text in group.get("article_text", pd.Series(dtype=str)))


def summarize_with_ollama(group: pd.DataFrame) -> str:
    ranked = group.copy()
    ranked["representative_score"] = ranked.apply(score_article, axis=1)
    ranked = ranked.sort_values("representative_score", ascending=False).head(3)

    parts = []
    for index, (_, row) in enumerate(ranked.iterrows(), start=1):
        body = clean_value(row.get("article_text", ""))[:700] or clean_value(row.get("excerpt", ""))[:260]
        parts.append(
            f"Πηγή {index}: {clean_value(row.get('site', ''))}\n"
            f"Τίτλος: {clean_value(row.get('title_clean', '') or row.get('title', ''))}\n"
            f"Κείμενο: {body}"
        )

    prompt = (
        "Συνόψισε σε 1-2 σύντομες ουδέτερες δημοσιογραφικές προτάσεις στα ελληνικά. "
        "Μην προσθέσεις γνώμη και μην αναφέρεις τις πηγές.\n\n"
        + "\n\n".join(parts)
    )
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.2, "num_predict": 120},
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=OLLAMA_SUMMARY_TIMEOUT_SECONDS)
    response.raise_for_status()
    text = clean_value(response.json().get("response", ""))
    if not text or "οδηγιες" in text.lower() or "πηγη" in text.lower()[:60]:
        return ""
    return text[:MAX_SUMMARY_LEN].rstrip(" ,;:-")


def build_summary(group: pd.DataFrame) -> str:
    global OLLAMA_AVAILABLE, OLLAMA_TIMEOUTS

    if OLLAMA_AVAILABLE and should_use_ollama(group):
        try:
            summary = summarize_with_ollama(group)
            if len(summary) >= MIN_SUMMARY_LEN:
                return summary
        except requests.exceptions.Timeout as exc:
            OLLAMA_TIMEOUTS += 1
            print(f"[WARN] Ollama summary timed out for cluster; using fallback ({OLLAMA_TIMEOUTS}/{OLLAMA_MAX_TIMEOUTS_PER_RUN}): {exc}")
            if OLLAMA_TIMEOUTS >= OLLAMA_MAX_TIMEOUTS_PER_RUN:
                OLLAMA_AVAILABLE = False
                print("[INFO] Ollama disabled for the rest of this run after repeated timeouts")
        except Exception as exc:
            print(f"[WARN] Ollama summary skipped for cluster: {exc}")
    return build_fallback_summary(group)


def build_canonical_stories(df: pd.DataFrame) -> pd.DataFrame:
    rows = []

    for cluster_id, group in df.groupby("cluster_id", dropna=False):
        representative = choose_representative_row(group)

        normalized_category = weighted_consensus(group, "normalized_category", "other").lower()
        if normalized_category == "local":
            normalized_category = "other"

        location = weighted_consensus(group, "location", "unknown").lower()
        geo_scope = weighted_consensus(group, "geo_scope", "unknown").lower()
        story_type = weighted_consensus(group, "story_type", "report").lower()
        category_source = weighted_consensus(group, "category_source", "fallback").lower()

        cluster_size = int(group["cluster_size"].max()) if "cluster_size" in group.columns else len(group)
        sources_count = int(group["site"].fillna("").astype(str).str.strip().replace("", pd.NA).dropna().nunique())
        summary = build_summary(group)

        rows.append(
            {
                "cluster_id": cluster_id,
                "cluster_size": max(cluster_size, len(group)),
                "sources_count": sources_count,
                "date": clean_value(representative.get("date", "")),
                "site": clean_value(representative.get("site", "")),
                "title": clean_value(representative.get("title_clean", "") or representative.get("title", "")),
                "excerpt": summary,
                "link": clean_value(representative.get("link", "")),
                "normalized_category": normalized_category,
                "location": location,
                "geo_scope": geo_scope,
                "story_type": story_type,
                "category_source": category_source,
                "category_confidence": weighted_consensus(group, "category_confidence", "0"),
                "low_value_flag": bool(
                    normalized_category in {"advertorial", "obituaries"}
                    or story_type in {"advertorial", "obituary", "ceremonial"}
                ),
                "needs_review": consensus_bool(group, "needs_review"),
                "editorial_priority": round(float(Counter(group["site"].fillna("").astype(str)).most_common(1)[0][1]) / max(len(group), 1), 3),
                "sources": collect_unique(group, "site"),
                "all_links": collect_unique(group, "link", separator=" | "),
                "incident_family": weighted_consensus(group, "incident_family", ""),
            }
        )

    return pd.DataFrame(rows)


def run_canonical() -> pd.DataFrame:
    global OLLAMA_AVAILABLE, OLLAMA_TIMEOUTS

    df = pd.read_csv(CLUSTERED_ARTICLES_CSV)

    required = [
        "cluster_id",
        "cluster_size",
        "site",
        "title_clean",
        "link",
        "excerpt",
        "article_text",
        "normalized_category",
        "location",
        "geo_scope",
        "story_type",
        "category_source",
        "needs_review",
        "is_obituary",
        "is_advertorial",
    ]
    for col in required:
        if col not in df.columns:
            df[col] = ""

    OLLAMA_TIMEOUTS = 0
    OLLAMA_AVAILABLE = ensure_ollama_available()
    if not OLLAMA_AVAILABLE:
        print("[INFO] Ollama unavailable; using deterministic fallback summaries")

    out = build_canonical_stories(df)
    CANONICAL_ARTICLES_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(CANONICAL_ARTICLES_CSV, index=False, encoding="utf-8-sig")

    print(f"[OK] Saved canonical stories: {CANONICAL_ARTICLES_CSV}")
    print(f"[OK] Total canonical stories: {len(out)}")

    return out
