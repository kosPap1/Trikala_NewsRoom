from src.analysis.normalizer import run_normalizer
from src.clustering.canonical import run_canonical
from src.clustering.dedup import run_dedup
from src.ranking.scorer import run_ranking
from src.scraper.pipeline import run_homepage_discovery


def main(skip_scraper: bool = False):
    if skip_scraper:
        print("[INFO] Skipping scraper; using existing raw CSV")
    else:
        run_homepage_discovery()
    run_normalizer()
    run_dedup()
    run_canonical()
    df = run_ranking()

    print("\nRanked preview:")
    preview_cols = [
        "rank",
        "publish_bucket",
        "importance_score",
        "title",
        "location",
        "normalized_category",
        "story_type",
        "cluster_size",
        "sources_count",
    ]
    available_cols = [col for col in preview_cols if col in df.columns]
    print(df[available_cols].head(20).to_string(index=False))


if __name__ == "__main__":
    main()
