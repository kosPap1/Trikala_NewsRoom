from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config.settings import RANKED_FEED_CSV, STATIC_DIR


app = FastAPI(
    title="Trikala News API",
    version="1.0.0",
    description="Hyperlocal ranked news feed for Trikala and surrounding areas.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

_cached_df: Optional[pd.DataFrame] = None
_last_mtime: Optional[float] = None


def clean_value(value):
    if pd.isna(value):
        return None
    return value


def load_data() -> pd.DataFrame:
    global _cached_df, _last_mtime

    path = Path(RANKED_FEED_CSV)
    if not path.exists():
        raise FileNotFoundError(f"Missing ranked feed: {path}")

    mtime = path.stat().st_mtime
    if _cached_df is None or _last_mtime != mtime:
        _cached_df = pd.read_csv(path)
        _last_mtime = mtime

        required = {
            "rank",
            "title",
            "site",
            "link",
            "normalized_category",
            "location",
            "geo_scope",
            "story_type",
            "importance_score",
            "homepage_score",
            "publish_bucket",
            "cluster_size",
            "sources_count",
        }
        missing = required - set(_cached_df.columns)
        if missing:
            raise ValueError(f"Ranked feed is missing columns: {sorted(missing)}")

    return _cached_df.copy()


def df_to_records(df: pd.DataFrame) -> list[dict]:
    return [{key: clean_value(value) for key, value in row.items()} for row in df.to_dict(orient="records")]


def paginate(df: pd.DataFrame, limit: int, offset: int) -> pd.DataFrame:
    return df.iloc[offset: offset + limit]


def apply_filters(
    df: pd.DataFrame,
    category: Optional[str] = None,
    location: Optional[str] = None,
    site: Optional[str] = None,
    q: Optional[str] = None,
    publish_bucket: Optional[str] = None,
) -> pd.DataFrame:
    out = df.copy()

    if category:
        out = out[out["normalized_category"].fillna("").str.lower() == category.lower()]
    if location:
        out = out[out["location"].fillna("").str.lower() == location.lower()]
    if site:
        out = out[out["site"].fillna("").str.lower() == site.lower()]
    if publish_bucket:
        out = out[out["publish_bucket"].fillna("").str.lower() == publish_bucket.lower()]
    if q:
        query = q.lower()
        out = out[
            out["title"].fillna("").str.lower().str.contains(query, regex=False)
            | out["excerpt"].fillna("").str.lower().str.contains(query, regex=False)
        ]

    return out


def apply_clean_feed_rules(
    df: pd.DataFrame,
    exclude_obituaries: bool = True,
    exclude_advertorial: bool = True,
    exclude_ceremonial: bool = True,
    min_score: float = 3.0,
    min_cluster_size: int = 1,
    exclude_drop_bucket: bool = True,
) -> pd.DataFrame:
    out = df.copy()

    if exclude_advertorial:
        out = out[out["normalized_category"].fillna("") != "advertorial"]
    if exclude_obituaries:
        out = out[out["normalized_category"].fillna("") != "obituaries"]
    if exclude_ceremonial:
        out = out[out["story_type"].fillna("") != "ceremonial"]
    if exclude_drop_bucket:
        out = out[out["publish_bucket"].fillna("") != "drop"]

    out = out[out["importance_score"].fillna(0) >= min_score]
    out = out[out["cluster_size"].fillna(1) >= min_cluster_size]
    return out


def sort_feed(df: pd.DataFrame, sort_by: str = "important") -> pd.DataFrame:
    if sort_by == "latest" and "parsed_date" in df.columns:
        return df.sort_values(
            by=["parsed_date", "homepage_score", "importance_score", "rank"],
            ascending=[False, False, False, True],
        )
    return df.sort_values(
        by=["homepage_score", "importance_score", "cluster_size", "rank"],
        ascending=[False, False, False, True],
    )


def feed_response(df: pd.DataFrame, limit: int, offset: int, meta: Optional[dict] = None) -> dict:
    total = len(df)
    page = paginate(df, limit=limit, offset=offset)
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "meta": meta or {},
        "items": df_to_records(page),
    }


def unique_story_limit(df: pd.DataFrame, limit: int) -> pd.DataFrame:
    seen = set()
    rows = []
    for _, row in df.iterrows():
        key = str(row.get("cluster_id", "") or row.get("link", "")).strip()
        if not key or key in seen:
            continue
        seen.add(key)
        rows.append(row)
        if len(rows) >= limit:
            break
    return pd.DataFrame(rows).reset_index(drop=True) if rows else df.head(0)


@app.get("/")
def homepage():
    index_path = Path(STATIC_DIR) / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return api_root()


@app.get("/api")
def api_root():
    return {
        "message": "Trikala News API is running",
        "endpoints": [
            "/health",
            "/news",
            "/top",
            "/news/{rank}",
            "/categories",
            "/locations",
            "/sites",
            "/feed",
            "/feed/homepage",
            "/feed/latest",
            "/feed/important",
            "/feed/trikala",
            "/feed/kalampaka",
        ],
    }


@app.get("/health")
def health():
    try:
        df = load_data()
        return {
            "status": "ok",
            "rows": len(df),
            "csv_path": str(RANKED_FEED_CSV),
            "bucket_counts": df["publish_bucket"].fillna("unknown").value_counts().to_dict(),
        }
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@app.get("/news")
def get_news(
    category: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    site: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    publish_bucket: Optional[str] = Query(default=None, pattern="^(hero|main|secondary|drop)$"),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    df = load_data()
    filtered = apply_filters(df, category, location, site, q, publish_bucket)
    filtered = filtered.sort_values(by=["homepage_score", "importance_score", "rank"], ascending=[False, False, True])
    return feed_response(
        filtered,
        limit,
        offset,
        {
            "mode": "raw_news",
            "category": category,
            "location": location,
            "site": site,
            "q": q,
            "publish_bucket": publish_bucket,
        },
    )


@app.get("/top")
def get_top_news(
    limit: int = Query(default=10, ge=1, le=100),
    category: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
):
    filtered = apply_filters(load_data(), category=category, location=location)
    filtered = sort_feed(filtered, "important").head(limit)
    return {"total": len(filtered), "items": df_to_records(filtered)}


@app.get("/news/{rank}")
def get_news_by_rank(rank: int):
    match = load_data()
    match = match[match["rank"] == rank]
    if match.empty:
        raise HTTPException(status_code=404, detail="Article not found")
    return df_to_records(match.head(1))[0]


@app.get("/categories")
def get_categories():
    counts = load_data()["normalized_category"].fillna("unknown").value_counts().reset_index()
    counts.columns = ["category", "count"]
    return {"items": counts.to_dict(orient="records")}


@app.get("/locations")
def get_locations():
    counts = load_data()["location"].fillna("unknown").value_counts().reset_index()
    counts.columns = ["location", "count"]
    return {"items": counts.to_dict(orient="records")}


@app.get("/sites")
def get_sites():
    counts = load_data()["site"].fillna("unknown").value_counts().reset_index()
    counts.columns = ["site", "count"]
    return {"items": counts.to_dict(orient="records")}


@app.get("/feed")
def get_feed(
    location: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    site: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    publish_bucket: Optional[str] = Query(default=None, pattern="^(hero|main|secondary|drop)$"),
    exclude_obituaries: bool = Query(default=True),
    exclude_advertorial: bool = Query(default=True),
    min_score: float = Query(default=3.0, ge=-10, le=50),
    min_cluster_size: int = Query(default=1, ge=1, le=50),
    sort_by: str = Query(default="important", pattern="^(important|latest)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    filtered = apply_filters(load_data(), category, location, site, q, publish_bucket)
    filtered = apply_clean_feed_rules(
        filtered,
        exclude_obituaries=exclude_obituaries,
        exclude_advertorial=exclude_advertorial,
        min_score=min_score,
        min_cluster_size=min_cluster_size,
    )
    filtered = sort_feed(filtered, sort_by)
    return feed_response(filtered, limit, offset, {"mode": "clean_feed", "sort_by": sort_by})


@app.get("/feed/homepage")
def get_homepage_feed(
    location: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    sort_by: str = Query(default="important", pattern="^(important|latest)$"),
    min_score: float = Query(default=3.5, ge=-10, le=50),
    hero_limit: int = Query(default=3, ge=1, le=10),
    main_limit: int = Query(default=8, ge=1, le=30),
    secondary_limit: int = Query(default=10, ge=1, le=30),
    offset: int = Query(default=0, ge=0),
):
    filtered = apply_filters(load_data(), category=category, location=location, q=q)
    filtered = apply_clean_feed_rules(filtered, min_score=min_score)
    filtered = sort_feed(filtered, sort_by)
    filtered = unique_story_limit(filtered, len(filtered))

    heroes = unique_story_limit(filtered[filtered["publish_bucket"] == "hero"], hero_limit)
    used = set(heroes["link"].dropna().astype(str)) if not heroes.empty else set()
    remainder = filtered[~filtered["link"].fillna("").isin(used)].iloc[offset:].reset_index(drop=True)

    main = unique_story_limit(remainder[remainder["publish_bucket"] == "main"], main_limit)
    main_links = set(main["link"].dropna().astype(str)) if not main.empty else set()
    secondary_pool = remainder[~remainder["link"].fillna("").isin(main_links)]
    secondary = unique_story_limit(secondary_pool[secondary_pool["publish_bucket"] == "secondary"], secondary_limit)

    return {
        "meta": {
            "mode": "homepage_feed",
            "location": location,
            "category": category,
            "q": q,
            "sort_by": sort_by,
            "offset": offset,
            "page_size": main_limit + secondary_limit,
        },
        "counts": {
            "all_filtered": int(len(filtered)),
            "hero": int(len(heroes)),
            "main": int(len(main)),
            "secondary": int(len(secondary)),
            "remainder_total": int(len(remainder)),
        },
        "pagination": {
            "offset": offset,
            "limit": main_limit + secondary_limit,
            "has_prev": offset > 0,
            "has_next": offset + main_limit + secondary_limit < len(filtered),
        },
        "hero": df_to_records(heroes),
        "main": df_to_records(main),
        "secondary": df_to_records(secondary),
    }


@app.get("/feed/latest")
def get_latest_feed(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    location: Optional[str] = Query(default=None),
):
    filtered = apply_filters(load_data(), location=location)
    filtered = apply_clean_feed_rules(filtered, min_score=2.0)
    return feed_response(sort_feed(filtered, "latest"), limit, offset, {"mode": "latest_feed", "location": location})


@app.get("/feed/important")
def get_important_feed(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    location: Optional[str] = Query(default=None),
):
    filtered = apply_filters(load_data(), location=location)
    filtered = apply_clean_feed_rules(filtered, min_score=4.0)
    return feed_response(sort_feed(filtered, "important"), limit, offset, {"mode": "important_feed", "location": location})


@app.get("/feed/trikala")
def get_trikala_feed(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: str = Query(default="important", pattern="^(important|latest)$"),
):
    filtered = apply_filters(load_data(), location="trikala")
    filtered = apply_clean_feed_rules(filtered, min_score=3.0)
    return feed_response(sort_feed(filtered, sort_by), limit, offset, {"mode": "trikala_feed", "sort_by": sort_by})


@app.get("/feed/kalampaka")
def get_kalampaka_feed(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: str = Query(default="important", pattern="^(important|latest)$"),
):
    filtered = apply_filters(load_data(), location="kalampaka")
    filtered = apply_clean_feed_rules(filtered, min_score=3.0)
    return feed_response(sort_feed(filtered, sort_by), limit, offset, {"mode": "kalampaka_feed", "sort_by": sort_by})
