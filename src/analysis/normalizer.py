from __future__ import annotations

import hashlib
import re
from collections import Counter
from urllib.parse import urlparse, urlunparse

import pandas as pd

from config.settings import (
    CATEGORY_COUNTS_CSV,
    CLASSIFICATION_REVIEW_CSV,
    NORMALIZED_ARTICLES_CSV,
    RAW_ARTICLES_CSV,
)
from src.geo.gazetteer import append_unknown_place, find_place, load_gazetteer
from src.utils.text import clean_whitespace, normalize_text


TITLE_NOISE_PATTERNS = [
    r"\(φώτο\)",
    r"\(φωτο\)",
    r"\(video\)",
    r"\(βίντεο\)",
    r"\(ηχητικό\)",
    r"\(pics?\)",
    r"\(vid\)",
    r"\s+\|\s+.*$",
]

STRUCTURAL_TITLE_PATTERNS = [
    "πολιτικη απορρητου",
    "privacy policy",
    "οροι χρησης",
    "επικοινωνια",
    "cookie policy",
    "wp-login.php",
    "forma kataggelias",
    "ανακοινωσεις/επιστολες",
    "ανακοινωσεις επιστολες",
    "ολα τα αθλητικα",
    "χρησιμα τηλεφωνα",
    "πρωτοσελιδα",
]

STRUCTURAL_URL_PATTERNS = [
    "/privacy",
    "/privacy-policy",
    "/politiki-aporrit",
    "/cookie-policy",
    "/wp-login.php",
    "/cdn-cgi/l/email-protection",
    "/category/",
    "/tag/",
]

LOCAL_LOCATION_TERMS = {
    "trikala": [
        "τρικαλα",
        "τρικαλων",
        "τρικκαίων",
        "τρικκαιων",
        "trikala",
        "ληθαιος",
        "ληθαιου",
        "ασκληπιου",
        "μυλος ματσοπουλου",
        "ματσοπουλ",
    ],
    "kalampaka": [
        "καλαμπακα",
        "καλαμπακας",
        "μετεωρα",
        "μετεωρων",
        "meteor",
        "kalampaka",
        "kalabaka",
        "καστρακι",
        "διαβα",
    ],
    "pyli": ["πυλη", "πυλης", "pyli", "pylis", "περτουλι", "ελατη", "μεσοχωρα", "ροπωτο", "γομφοι"],
    "farkadona": ["φαρκαδονα", "φαρκαδονας", "farkadona", "ζαρκο", "πετροπορο", "πηνειαδα"],
    "oichalia": ["οιχαλια", "oichalia", "πετρωτο", "κλοκοτος", "γλινος"],
}

SITE_LOCATION_HINTS = {
    "kalabakacity": "kalampaka",
    "tameteora": "kalampaka",
    "stagonnews": "kalampaka",
    "pylinews": "pyli",
    "farkadonaday": "farkadona",
}

INTERNATIONAL_TERMS = [
    "ουκρανια",
    "ρωσια",
    "ισραηλ",
    "γαζα",
    "ηπα",
    "αμερικη",
    "ευρωπη",
    "γαλλια",
    "γερμανια",
    "τουρκια",
    "πακισταν",
    "κινα",
    "χιλη",
    "δανια",
    "ιραν",
    "λιβανο",
    "κιελο",
    "κοσμος",
    "διεθνη",
]

NATIONAL_TERMS = [
    "αθηνα",
    "θεσσαλονικη",
    "κυβερνηση",
    "μητσοτακ",
    "βουλη",
    "πανελλαδικ",
    "ελλαδα",
    "λαρισα",
    "καρδιτσα",
    "βολος",
    "ευβοια",
    "λευκαδα",
    "αγχιαλο",
]

CATEGORY_RULES = {
    "obituaries": [
        "κηδεια",
        "κηδευεται",
        "κηδευουμε",
        "απεβιωσε",
        "εφυγε απο τη ζωη",
        "θανουσα",
        "θανοντα",
        "μνημοσυνο",
        "σορος",
        "ετων",
    ],
    "advertorial": [
        "ενοικιαζεται",
        "πωλειται",
        "ζητειται",
        "θεση εργασιας",
        "προσωπικο",
        "ρεσεψιονιστ",
        "receptionist",
        "καμαριερα",
        "σερβιτορος",
        "μισθος",
        "τηλεφωνο επικοινωνιας",
        "αγροτεμαχιο",
        "διατιθεται",
        "πωληση",
        "προσφορα",
        "εκπτωσεις",
        "καταστημα",
        "shopping",
        "brand",
        "χορηγ",
        "διαφημ",
        "αγγελια",
    ],
    "crime": [
        "συλληψη",
        "συνεληφθη",
        "χειροπεδες",
        "κλοπη",
        "ληστεια",
        "διαρρηξη",
        "ναρκωτικ",
        "δικογραφια",
        "αστυνομια",
        "ξυλοδαρμ",
        "απατη",
        "μαχαιρ",
        "πυροβολ",
    ],
    "accident": [
        "τροχαιο",
        "ατυχημα",
        "τραυματιας",
        "νεκρος",
        "φωτια",
        "πυρκαγια",
        "πυροσβεστικη",
        "εκαβ",
        "παρασυρ",
        "συγκρουση",
        "ανατροπη",
    ],
    "sports": [
        "αο τρικαλα",
        "αοτ",
        "ποδοσφαιρο",
        "μπασκετ",
        "πρωταθλημα",
        "κυπελλο",
        "γηπεδο",
        "γκολ",
        "αθλητ",
        "διαιτητ",
        "ομαδα",
    ],
    "politics": [
        "δημαρχ",
        "δημος",
        "δημοτικο συμβουλιο",
        "περιφερεια",
        "περιφερειαρχ",
        "βουλευτ",
        "υπουργ",
        "εκλογ",
        "αντιδημαρχ",
        "κουρετας",
        "αγοραστος",
    ],
    "economy": [
        "οικονομ",
        "αγορα",
        "τιμες",
        "επενδυση",
        "ρευμα",
        "δεη",
        "ελγα",
        "εσπα",
        "φορο",
        "αγροτ",
        "κτηνοτροφ",
        "επιμελητηριο",
        "αποζημιωσεις",
    ],
    "religion": [
        "εκκλησια",
        "μητροπολ",
        "ιερος",
        "ναος",
        "επιταφιος",
        "ανασταση",
        "πασχα",
        "αγιο φως",
        "λειτουργια",
        "μονη",
    ],
    "culture": [
        "πολιτισ",
        "φεστιβαλ",
        "συναυλια",
        "θεατρ",
        "κινηματογραφ",
        "εκθεση",
        "βιβλιο",
        "παρουσιαση",
        "μουσικη",
        "μουσειο",
    ],
    "society": [
        "κοινων",
        "υγεια",
        "νοσοκομ",
        "σχολ",
        "μαθητ",
        "εκπαιδευ",
        "συλλογος",
        "δωρεα",
        "εθελοντ",
        "παιδι",
    ],
    "announcements": [
        "ανακοινωση",
        "προγραμμα",
        "ωραριο",
        "αιτησεις",
        "προσκληση",
        "δελτιο τυπου",
        "διακοπη ρευματος",
        "διακοπη νερου",
        "δρομολογια",
    ],
}

CEREMONIAL_TERMS = [
    "χρονια πολλα",
    "καλη ανασταση",
    "καλο πασχα",
    "πασχαλινο μηνυμα",
    "ευχες",
    "χαιρετισμος",
]

EVENT_TERMS = ["εκδηλωση", "ημεριδα", "γιορτη", "φεστιβαλ", "συναυλια", "παρουσιαση", "προβολη"]
SERVICE_TERMS = ["διακοπη", "ωραριο", "αιτησεις", "προγραμμα", "δρομολογια"]


def clean_title(title: str) -> str:
    out = clean_whitespace(title)
    for pattern in TITLE_NOISE_PATTERNS:
        out = re.sub(pattern, "", out, flags=re.IGNORECASE)
    return clean_whitespace(out).strip(" -|")


def normalize_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    return urlunparse(parsed._replace(query="", fragment="")).rstrip("/").strip()


def is_structural_page(title: str, link: str) -> bool:
    text = normalize_text(title)
    url = link.lower()
    return any(term in text for term in STRUCTURAL_TITLE_PATTERNS) or any(term in url for term in STRUCTURAL_URL_PATTERNS)


def count_matches(text: str, terms: list[str]) -> int:
    return sum(1 for term in terms if term in text)


def classify_category(title: str, excerpt: str, article_text: str, raw_category: str, link: str) -> tuple[str, str, float, bool]:
    text = normalize_text(" | ".join([title, excerpt, article_text[:2000], raw_category, link]))
    short_text = normalize_text(" | ".join([title, excerpt, raw_category, link]))

    if count_matches(text, CATEGORY_RULES["obituaries"]) >= 2:
        return "obituaries", "rule", 1.0, False
    if "κηδει" in normalize_text(raw_category) and count_matches(text, CATEGORY_RULES["obituaries"]) >= 1:
        return "obituaries", "rule", 1.0, False

    if count_matches(text, CATEGORY_RULES["advertorial"]) >= 2:
        return "advertorial", "rule", 1.0, False
    if any(term in normalize_text(title) for term in ["ζητειται", "πωλειται", "ενοικιαζεται"]):
        return "advertorial", "rule", 1.0, False
    if any(term in normalize_text(raw_category) for term in ["αγγελι", "προσφο", "διαφημ"]) and count_matches(text, CATEGORY_RULES["advertorial"]) >= 1:
        return "advertorial", "rule", 1.0, False

    if count_matches(short_text, CATEGORY_RULES["crime"]) >= 1:
        return "crime", "rule", 0.95, False
    if count_matches(short_text, CATEGORY_RULES["accident"]) >= 2:
        return "accident", "rule", 0.95, False
    if count_matches(short_text, CATEGORY_RULES["sports"]) >= 2 or "athlit" in link.lower() or "sports" in link.lower():
        return "sports", "rule", 0.9, False

    scored: list[tuple[str, int]] = []
    for category in ["politics", "economy", "religion", "culture", "society", "announcements"]:
        matches = count_matches(short_text, CATEGORY_RULES[category])
        if matches >= 2:
            scored.append((category, matches))

    if not scored:
        title_text = normalize_text(title)
        if any(term in title_text for term in ["κουρετας", "αγοραστος", "δημαρχ", "δημος", "περιφερειαρχ"]):
            return "politics", "rule", 0.82, False
        if any(term in title_text for term in ["κτηνοτροφ", "αγροτ", "αποζημιωσ", "επιχειρησ"]):
            return "economy", "rule", 0.78, False
        if any(term in title_text for term in ["διακοπη κυκλοφοριας", "διακοπη ρευματος", "διακοπη νερου"]):
            return "announcements", "rule", 0.85, False

    if scored:
        category, matches = sorted(scored, key=lambda x: x[1], reverse=True)[0]
        return category, "rule", min(0.92, 0.7 + matches * 0.08), False

    return "other", "fallback", 0.0, True


def detect_story_type(category: str, title: str, excerpt: str) -> tuple[str, bool, bool]:
    text = normalize_text(f"{title} | {excerpt}")
    if category == "obituaries":
        return "obituary", True, False
    if category == "advertorial":
        return "advertorial", False, True
    if any(term in text for term in CEREMONIAL_TERMS):
        return "ceremonial", False, False
    if any(term in text for term in SERVICE_TERMS):
        return "service", False, False
    if any(term in text for term in EVENT_TERMS):
        return "event", False, False
    if category in {"crime", "accident"}:
        return "breaking", False, False
    return "report", False, False


def location_from_area(area: str, place: str) -> str:
    if place == "kalampaka" or area == "meteora":
        return "kalampaka"
    if area in {"trikala", "pyli", "farkadona"}:
        return area
    return "unknown"


def has_local_location_signal(text: str, gazetteer: dict) -> bool:
    normalized = normalize_text(text)
    geo = find_place(text, gazetteer)
    if location_from_area(geo["area"], geo["place"]) != "unknown":
        return True
    return any(term in normalized for terms in LOCAL_LOCATION_TERMS.values() for term in terms)


def explicit_nonlocal_scope(text: str) -> str:
    normalized = normalize_text(text)
    if any(term in normalized for term in INTERNATIONAL_TERMS):
        return "international"
    if any(term in normalized for term in NATIONAL_TERMS):
        return "national"
    return ""


def detect_location(title: str, excerpt: str, article_text: str, site: str, gazetteer: dict) -> tuple[str, str, str, float]:
    title_excerpt = " | ".join([title, excerpt])
    if explicit_nonlocal_scope(title_excerpt) and not has_local_location_signal(title_excerpt, gazetteer):
        return "unknown", "unknown", "unknown", 0.0

    text = " | ".join([title, excerpt, article_text[:1200]])
    geo = find_place(text, gazetteer)
    place = geo["place"]
    area = geo["area"]
    location = location_from_area(area, place)

    if location != "unknown":
        return place, area, location, 1.0

    normalized = normalize_text(text)
    for candidate, terms in LOCAL_LOCATION_TERMS.items():
        if any(term in normalized for term in terms):
            return candidate, "meteora" if candidate == "kalampaka" else candidate, candidate, 0.9

    hint = SITE_LOCATION_HINTS.get(site.lower(), "")
    if hint and not any(term in normalized for term in INTERNATIONAL_TERMS + NATIONAL_TERMS):
        return hint, "meteora" if hint == "kalampaka" else hint, hint, 0.4

    return "unknown", "unknown", "unknown", 0.0


def detect_geo_scope(title: str, excerpt: str, article_text: str, location: str) -> str:
    title_excerpt_scope = explicit_nonlocal_scope(" | ".join([title, excerpt]))
    if title_excerpt_scope and location == "unknown":
        return title_excerpt_scope

    text = normalize_text(" | ".join([title, excerpt, article_text[:1200]]))
    if location != "unknown":
        return "local"
    if any(term in text for term in INTERNATIONAL_TERMS):
        return "international"
    if any(term in text for term in NATIONAL_TERMS):
        return "national"
    return "unknown"


def make_title_key(title: str) -> str:
    return normalize_text(title)


def make_dedup_key(site: str, title: str, link: str) -> str:
    payload = f"{normalize_text(site)}|{make_title_key(title)}|{normalize_url(link)}"
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


def try_extract_unknown_candidate(title: str) -> str:
    patterns = [
        r"\bστο\s+([A-ZΑ-ΩΆ-Ώ][\wΑ-Ωα-ωΆ-ώϊϋΐΰ-]+)",
        r"\bστη\s+([A-ZΑ-ΩΆ-Ώ][\wΑ-Ωα-ωΆ-ώϊϋΐΰ-]+)",
        r"\bστην\s+([A-ZΑ-ΩΆ-Ώ][\wΑ-Ωα-ωΆ-ώϊϋΐΰ-]+)",
        r"\bαπό\s+([A-ZΑ-ΩΆ-Ώ][\wΑ-Ωα-ωΆ-ώϊϋΐΰ-]+)",
        r"\bστον\s+([A-ZΑ-ΩΆ-Ώ][\wΑ-Ωα-ωΆ-ώϊϋΐΰ-]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, title)
        if match:
            return clean_whitespace(match.group(1))
    return ""


def save_review_outputs(df: pd.DataFrame) -> None:
    CATEGORY_COUNTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    counts = Counter(df["normalized_category"].fillna("other").astype(str))
    pd.DataFrame(
        [{"normalized_category": category, "count": count} for category, count in counts.most_common()]
    ).to_csv(CATEGORY_COUNTS_CSV, index=False, encoding="utf-8-sig")

    review_cols = [
        "site",
        "title",
        "link",
        "normalized_category",
        "category_source",
        "category_confidence",
        "location",
        "geo_scope",
        "story_type",
        "needs_review",
    ]
    review = df[df["needs_review"].fillna(False)].copy()
    review[[col for col in review_cols if col in review.columns]].to_csv(
        CLASSIFICATION_REVIEW_CSV,
        index=False,
        encoding="utf-8-sig",
    )


def run_normalizer() -> pd.DataFrame:
    if not RAW_ARTICLES_CSV.exists():
        raise FileNotFoundError(f"Missing raw CSV: {RAW_ARTICLES_CSV}")

    df = pd.read_csv(RAW_ARTICLES_CSV)
    required = ["site", "source_tier", "date", "category", "title", "link", "url", "excerpt", "article_text", "raw_section"]
    for col in required:
        if col not in df.columns:
            df[col] = ""

    gazetteer = load_gazetteer()
    rows = []

    for _, row in df.iterrows():
        site = clean_whitespace(str(row.get("site", "")))
        source_tier = clean_whitespace(str(row.get("source_tier", "")))
        date = clean_whitespace(str(row.get("date", "")))
        raw_category = clean_whitespace(str(row.get("category", "")))
        title = clean_title(str(row.get("title", "")))
        link = normalize_url(clean_whitespace(str(row.get("link", "") or row.get("url", ""))))
        excerpt = clean_whitespace(str(row.get("excerpt", "")))
        article_text = clean_whitespace(str(row.get("article_text", "")))
        raw_section = clean_whitespace(str(row.get("raw_section", "")))

        if not title or not link or is_structural_page(title, link):
            continue

        category, category_source, category_confidence, needs_review = classify_category(
            title=title,
            excerpt=excerpt,
            article_text=article_text,
            raw_category=raw_category or raw_section,
            link=link,
        )
        story_type, is_obituary, is_advertorial = detect_story_type(category, title, excerpt)

        place, area, location, location_confidence = detect_location(title, excerpt, article_text, site, gazetteer)
        geo_scope = detect_geo_scope(title, excerpt, article_text, location)

        if location == "unknown":
            candidate = try_extract_unknown_candidate(title)
            if candidate:
                append_unknown_place(candidate, title, site, link)

        if category == "other" or geo_scope in {"national", "international"}:
            needs_review = True

        rows.append(
            {
                "fetched_at": clean_whitespace(str(row.get("fetched_at", ""))),
                "site": site,
                "source_tier": source_tier,
                "date": date,
                "category": raw_category,
                "raw_section": raw_section,
                "title": title,
                "title_clean": title,
                "title_key": make_title_key(title),
                "link": link,
                "url": link,
                "excerpt": excerpt,
                "raw_excerpt": clean_whitespace(str(row.get("raw_excerpt", ""))),
                "article_text": article_text,
                "article_text_len": len(article_text),
                "normalized_category": category,
                "location": location,
                "location_confidence": round(location_confidence, 3),
                "geo_scope": geo_scope,
                "place": place,
                "area": area,
                "matched_alias": "",
                "story_type": story_type,
                "category_source": category_source,
                "category_confidence": round(category_confidence, 3),
                "needs_review": bool(needs_review),
                "is_obituary": bool(is_obituary),
                "is_advertorial": bool(is_advertorial),
                "dedup_key": make_dedup_key(site, title, link),
            }
        )

    out = pd.DataFrame(rows)
    NORMALIZED_ARTICLES_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(NORMALIZED_ARTICLES_CSV, index=False, encoding="utf-8-sig")
    save_review_outputs(out)

    print(f"[OK] Saved normalized CSV: {NORMALIZED_ARTICLES_CSV}")
    print(f"[OK] Total normalized rows: {len(out)}")
    print("[OK] Category counts:")
    if not out.empty:
        print(out["normalized_category"].value_counts().to_string())

    return out
