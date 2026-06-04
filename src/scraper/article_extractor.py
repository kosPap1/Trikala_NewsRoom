from __future__ import annotations

import re

from bs4 import BeautifulSoup

from src.utils.text import clean_whitespace, normalize_text


MAX_ARTICLE_TEXT_CHARS = 9000

SITE_BODY_SELECTORS = {
    "trikalavoice": [".td-post-content", "article .entry-content", ".entry-content"],
    "trikalanews": [".td-post-content", "article .entry-content", ".entry-content", ".post-content"],
    "trikalaola": [".td-post-content", "article .entry-content", ".entry-content"],
    "trikalaonline": [".post-content", ".entry-content", "article .entry-content", "article"],
    "trikalaopinion": [".td-post-content", "article .entry-content", ".entry-content", ".post-content"],
    "trikalafocus": [".td-post-content", "article .entry-content", ".entry-content", ".post-content"],
    "trikalaerevna": [".entry-content", ".post-content", "article .entry-content", "article"],
    "kalabakacity": [".entry-content", ".post-content", "article .entry-content", "article"],
    "tameteora": [".entry-content", ".post-content", "article .entry-content", "article"],
    "stagonnews": [".entry-content", ".post-content", "article .entry-content", "article"],
    "pylinews": [".entry-content", ".post-content", "article .entry-content", "article"],
    "farkadonaday": [".entry-content", ".post-content", "article .entry-content", "article"],
}

REMOVE_SELECTORS = [
    "script",
    "style",
    "noscript",
    "iframe",
    "form",
    "button",
    "svg",
    "figure figcaption",
    ".sharedaddy",
    ".jp-relatedposts",
    ".related-posts",
    ".related_posts",
    ".yarpp-related",
    ".post-tags",
    ".tags",
    ".social-share",
    ".socials",
    ".share",
    ".heateor_sss_sharing_container",
    ".addtoany_share_save_container",
    ".code-block",
    ".advertisement",
    ".adsbygoogle",
    ".widget",
    ".comments",
    "#comments",
    ".td-a-rec",
    ".td_block_wrap",
    ".td-post-sharing",
]

BAD_PHRASES = [
    "διαβαστε επισης",
    "σχετικα αρθρα",
    "μοιραστειτε το",
    "ακολουθηστε μας",
    "κανε like",
    "read more",
    "share this",
    "related posts",
]

DATE_SELECTORS = [
    "time[datetime]",
    "time",
    ".entry-date",
    ".published",
    ".post-date",
    ".td-post-date",
    ".btArticleDate",
]

EXCERPT_SELECTORS = [
    "meta[property='og:description']",
    "meta[name='description']",
    ".td-post-sub-title",
    ".entry-summary",
    ".post-excerpt",
]


def cleanup_article_container(node: BeautifulSoup) -> None:
    for selector in REMOVE_SELECTORS:
        for found in node.select(selector):
            found.decompose()

    noisy_class = re.compile(r"share|social|related|comment|promo|banner|widget|ads", re.I)
    for found in node.find_all(attrs={"class": noisy_class}):
        found.decompose()


def collect_text_parts(node: BeautifulSoup) -> list[str]:
    parts: list[str] = []
    seen: set[str] = set()

    for elem in node.select("p, li, h2, h3, blockquote"):
        text = clean_whitespace(elem.get_text(" ", strip=True))
        if len(text) < 35:
            continue

        lowered = normalize_text(text)
        if any(bad in lowered for bad in BAD_PHRASES):
            continue
        if text in seen:
            continue

        seen.add(text)
        parts.append(text)

    return parts


def score_text(text: str) -> int:
    if not text:
        return 0

    words = text.split()
    unique_ratio = (len(set(words)) / len(words)) if words else 0.0
    return len(text) + min(len(words) * 4, 900) + int(unique_ratio * 500)


def build_text_from_node(node) -> str:
    cloned = BeautifulSoup(str(node), "html.parser")
    cleanup_article_container(cloned)
    return clean_whitespace("\n".join(collect_text_parts(cloned)))[:MAX_ARTICLE_TEXT_CHARS]


def is_good_enough(text: str) -> bool:
    return len(text) >= 120 and len(text.split()) >= 20


def extract_article_text(site: str, html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    selectors = SITE_BODY_SELECTORS.get(site, []) + [
        "article .entry-content",
        ".td-post-content",
        ".entry-content",
        ".post-content",
        "article",
        "main article",
        "main",
    ]

    best_text = ""
    best_score = -1

    for selector in selectors:
        for node in soup.select(selector):
            text = build_text_from_node(node)
            score = score_text(text)
            if score > best_score:
                best_text = text
                best_score = score
            if is_good_enough(text):
                return text

    body = soup.body
    if body:
        text = build_text_from_node(body)
        if score_text(text) > best_score:
            best_text = text

    return best_text


def extract_excerpt(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for selector in EXCERPT_SELECTORS:
        node = soup.select_one(selector)
        if not node:
            continue
        value = node.get("content", "") if node.name == "meta" else node.get_text(" ", strip=True)
        value = clean_whitespace(value)
        if len(value) >= 35:
            return value[:500]

    return ""


def extract_date(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for selector in DATE_SELECTORS:
        node = soup.select_one(selector)
        if not node:
            continue
        value = clean_whitespace(node.get("datetime", "") or node.get_text(" ", strip=True))
        if value:
            return value

    text = clean_whitespace(soup.get_text(" ", strip=True))
    match = re.search(r"\b\d{1,2}/\d{1,2}/\d{4}\b", text)
    return match.group(0) if match else ""
