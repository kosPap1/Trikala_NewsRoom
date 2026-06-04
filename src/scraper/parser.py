from __future__ import annotations

from urllib.parse import urljoin, urlparse, unquote

from bs4 import BeautifulSoup

from src.utils.text import clean_whitespace


SITE_LISTING_SELECTORS = {
    "trikalavoice": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "trikalanews": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "trikalaola": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "trikalaonline": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "trikalafocus": [
        "h2.bt_bb_headline a",
        "h3.bt_bb_headline a",
        "article a[rel='bookmark']",
        "h2.entry-title a",
    ],
    "trikalaerevna": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "trikalaopinion": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "kalabakacity": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "tameteora": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "stagonnews": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "pylinews": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
    "farkadonaday": [
        "h3.entry-title a",
        "h2.entry-title a",
        ".td-module-title a",
        "article a[rel='bookmark']",
    ],
}


def is_valid_article_url(url: str, allowed_domains: list[str]) -> bool:
    if not url:
        return False

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False

    domain = parsed.netloc.lower()
    if domain not in allowed_domains:
        return False

    path = parsed.path.lower().strip()
    if not path or path == "/":
        return False

    blocked_fragments = [
        "/tag/",
        "/author/",
        "/page/",
        "/wp-content/",
        "/feed/",
        "/comments/",
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".gif",
        ".pdf",
        "javascript:",
    ]

    if any(fragment in url.lower() for fragment in blocked_fragments):
        return False

    return True


def normalize_link(href: str, base_url: str) -> str:
    return urljoin(base_url, href).strip()


def extract_raw_section_from_url(url: str, site_key: str) -> str:
    parsed = urlparse(url)
    parts = [unquote(p).strip("/ ").lower() for p in parsed.path.split("/") if p.strip("/ ")]

    if not parts:
        return ""

    if site_key in {
        "trikalavoice",
        "trikalanews",
        "trikalaola",
        "trikalaonline",
        "trikalaerevna",
        "trikalaopinion",
        "kalabakacity",
        "tameteora",
        "stagonnews",
        "pylinews",
        "farkadonaday",
    }:
        return parts[0]

    return ""


def extract_with_selectors(soup: BeautifulSoup, source: dict) -> list[dict]:
    source_key = source["key"]
    base_url = source["base_url"]
    tier = source["tier"]
    allowed_domains = source.get("allowed_domains", [])
    selectors = SITE_LISTING_SELECTORS.get(source_key, [])

    items = []
    seen = set()

    for selector in selectors:
        for a in soup.select(selector):
            href = a.get("href", "").strip()
            title = clean_whitespace(a.get_text(" ", strip=True))

            if not href or not title or len(title) < 12:
                continue

            full_url = normalize_link(href, base_url)

            if not is_valid_article_url(full_url, allowed_domains):
                continue

            key = (title.lower(), full_url)
            if key in seen:
                continue
            seen.add(key)

            items.append(
                {
                    "site": source_key,
                    "source_tier": tier,
                    "title": title,
                    "url": full_url,
                    "raw_section": extract_raw_section_from_url(full_url, source_key),
                    "discovered_from": "site_selector",
                }
            )

    return items


def extract_generic_links(soup: BeautifulSoup, source: dict) -> list[dict]:
    source_key = source["key"]
    base_url = source["base_url"]
    tier = source["tier"]
    allowed_domains = source.get("allowed_domains", [])

    items = []
    seen = set()

    for a in soup.find_all("a", href=True):
        href = a.get("href", "").strip()
        title = clean_whitespace(a.get_text(" ", strip=True))

        if not href or not title or len(title) < 12:
            continue

        full_url = normalize_link(href, base_url)

        if not is_valid_article_url(full_url, allowed_domains):
            continue

        key = (title.lower(), full_url)
        if key in seen:
            continue
        seen.add(key)

        items.append(
            {
                "site": source_key,
                "source_tier": tier,
                "title": title,
                "url": full_url,
                "raw_section": extract_raw_section_from_url(full_url, source_key),
                "discovered_from": "generic_fallback",
            }
        )

    return items


def extract_candidate_links(html: str, source: dict) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")

    items = extract_with_selectors(soup, source)

    if len(items) >= 8:
        return items

    generic_items = extract_generic_links(soup, source)

    merged = {}
    for item in items + generic_items:
        merged[(item["title"].lower(), item["url"])] = item

    return list(merged.values())
